#include "net/sync_service.h"

#include <ArduinoJson.h>
#include <WiFi.h>
#include <math.h>
#include <time.h>

#include "app/log.h"
#include "core/time_utils.h"

namespace {
constexpr uint32_t kSelfRefreshMs = 10UL * 60UL * 1000UL;
constexpr uint32_t kServerRetryMs = 15000;
constexpr uint32_t kLoopDelayMs = 200;
constexpr uint8_t kTelemetryBatch = 20;
constexpr uint8_t kEventBatch = 20;
constexpr uint8_t kMaxBatchesPerCycle = 10;
constexpr uint32_t kTaskStack = 16384;

TelemetryRecord gTelemetryBatch[kTelemetryBatch];
NodeEvent gEventBatch[kEventBatch];
Schedule gReceived;

void addDetails(JsonObject details, const NodeEvent& event) {
  char iso[24];
  switch (event.kind) {
    case EventKind::SwitchVerified:
    case EventKind::SwitchFailed:
      details["target"] = event.flag ? "on" : "off";
      details["expected_a"] = event.value1;
      details["measured_a"] = event.value2;
      break;
    case EventKind::LimitTripped:
    case EventKind::LimitCleared:
      details["reason"] = limitReasonName(static_cast<LimitReason>(event.flag));
      details["value"] = event.value1;
      details["threshold"] = event.value2;
      break;
    case EventKind::ScheduleApplied:
    case EventKind::ScheduleExpired:
      details["plan_id"] = event.note;
      details["slots"] = static_cast<int>(event.value1);
      if (event.aux != 0) {
        formatIsoUtc(event.aux, iso, sizeof(iso));
        details["expires_at"] = iso;
      }
      break;
    case EventKind::ScheduleRejected:
      details["error"] = event.note;
      break;
    case EventKind::Boot:
      details["firmware"] = event.note;
      details["reset_reason"] = event.aux;
      break;
    case EventKind::ConfigChanged:
      details["setting"] = event.note;
      break;
  }
}
}

SyncService::SyncService(ConfigStore& config, SharedState& shared, EventJournal& journal,
                         RingFile<TelemetryRecord>& telemetry, WifiManager& wifi, ApiClient& api,
                         PowerManager& power)
    : config_(config),
      shared_(shared),
      journal_(journal),
      telemetry_(telemetry),
      wifi_(wifi),
      api_(api),
      power_(power) {}

void SyncService::start() {
  xTaskCreatePinnedToCore(taskEntry, "sync", kTaskStack, this, 1, nullptr, 0);
}

void SyncService::taskEntry(void* self) { static_cast<SyncService*>(self)->run(); }

void SyncService::publishStatus() {
  status_.wifiConnected = WiFi.status() == WL_CONNECTED;
  status_.clockSynced = nowEpoch() != 0;
  status_.rssi = status_.wifiConnected ? WiFi.RSSI() : 0;
  strlcpy(status_.ip, status_.wifiConnected ? WiFi.localIP().toString().c_str() : "-",
          sizeof(status_.ip));
  shared_.setStatus(status_);
}

void SyncService::run() {
  NodeConfig cfg = config_.snapshot();
  api_.configure(cfg.serverUrl, cfg.deviceKey);
  wifi_.begin(cfg.wifiSsid, cfg.wifiPass);

  bool ntpStarted = false;
  bool clockReported = false;
  bool selfOk = false;
  bool scheduleDue = true;
  bool uploadDue = false;
  uint32_t lastSelfMs = 0, lastScheduleMs = 0, lastUploadMs = millis();

  for (;;) {
    if (shared_.consumeReconnectRequest()) {
      cfg = config_.snapshot();
      wifi_.reconnect(cfg.wifiSsid, cfg.wifiPass);
      selfOk = false;
      scheduleDue = true;
      keyWarned_ = false;
    }
    cfg = config_.snapshot();
    if (cfg.serverUrl != api_.baseUrl() || cfg.deviceKey != api_.deviceKey()) {
      api_.configure(cfg.serverUrl, cfg.deviceKey);
      logf("API", "server %s", cfg.serverUrl.c_str());
      selfOk = false;
      scheduleDue = true;
      keyWarned_ = false;
    }

    const bool connected = wifi_.maintain();
    publishStatus();
    if (!connected) {
      vTaskDelay(pdMS_TO_TICKS(500));
      continue;
    }
    if (wifi_.justConnected()) {
      power_.applyWifiSleep();
      if (!ntpStarted) {
        configTime(0, 0, "pool.ntp.org", "time.google.com");
        ntpStarted = true;
        logf("TIME", "NTP sync started");
      }
      scheduleDue = true;
      uploadDue = true;
    }
    if (nowEpoch() == 0) {
      vTaskDelay(pdMS_TO_TICKS(500));
      continue;
    }
    if (!clockReported) {
      char iso[24];
      formatIsoUtc(nowEpoch(), iso, sizeof(iso));
      logf("TIME", "clock synchronized: %s", iso);
      clockReported = true;
    }
    if (cfg.deviceKey.isEmpty()) {
      if (!keyWarned_) {
        logf("API", "no device key; set it with: set key <api_key>");
        keyWarned_ = true;
      }
      vTaskDelay(pdMS_TO_TICKS(1000));
      continue;
    }

    const uint32_t now = millis();
    if (!selfOk || now - lastSelfMs >= kSelfRefreshMs) {
      const bool wasOk = selfOk;
      selfOk = fetchSelf();
      lastSelfMs = now;
      if (!selfOk) {
        vTaskDelay(pdMS_TO_TICKS(kServerRetryMs));
        continue;
      }
      if (!wasOk) {
        scheduleDue = true;
        uploadDue = true;
      }
    }
    if (scheduleDue || now - lastScheduleMs >= cfg.schedulePollS * 1000UL) {
      fetchSchedule();
      lastScheduleMs = now;
      scheduleDue = false;
    }
    const uint32_t uploadMs = PowerManager::uploadIntervalS(cfg.powerMode, cfg.uploadIntervalS) * 1000UL;
    if (shared_.consumeSyncRequest() || uploadDue || now - lastUploadMs >= uploadMs) {
      uploadTelemetry();
      uploadEvents();
      lastUploadMs = now;
      uploadDue = false;
    }
    publishStatus();
    vTaskDelay(pdMS_TO_TICKS(kLoopDelayMs));
  }
}

bool SyncService::fetchSelf() {
  const HttpResponse response = api_.get("/nodes/self");
  status_.lastHttpCode = response.code;
  status_.serverOk = response.code == 200;
  if (response.code != 200) {
    if (response.code == 401) {
      logf("API", "GET /nodes/self -> 401: device key rejected");
    } else {
      logf("API", "GET /nodes/self -> %d %s", response.code, response.body.substring(0, 80).c_str());
    }
    return false;
  }
  JsonDocument doc;
  if (deserializeJson(doc, response.body)) {
    logf("ERROR", "GET /nodes/self: invalid JSON");
    return false;
  }
  const uint32_t limitMa = doc["current_limit_ma"] | 0;
  if (limitMa > 0) config_.setCurrentLimitMa(limitMa);
  strlcpy(status_.serial, doc["serial_number"] | "?", sizeof(status_.serial));
  logf("API", "node %s status=%s current_limit=%lu mA", status_.serial, doc["status"] | "?",
       static_cast<unsigned long>(limitMa));
  return true;
}

void SyncService::fetchSchedule() {
  const HttpResponse response = api_.get("/nodes/self/schedule");
  status_.lastHttpCode = response.code;
  if (response.code != 200) {
    status_.serverOk = false;
    logf("API", "GET /nodes/self/schedule -> %d; keeping the current schedule", response.code);
    return;
  }
  status_.serverOk = true;
  status_.lastScheduleEpoch = nowEpoch();

  JsonDocument doc;
  ScheduleError error = deserializeJson(doc, response.body) ? ScheduleError::BadJson
                                                            : parseSchedule(doc.as<JsonVariantConst>(), gReceived);
  if (error != ScheduleError::None) {
    // the invalid schedule is not applied; the node keeps the last valid one
    if (error != lastRejection_) {
      journal_.emit(EventKind::ScheduleRejected, -1, static_cast<uint8_t>(error), 0, 0, 0,
                    scheduleErrorName(error));
    }
    lastRejection_ = error;
    return;
  }
  lastRejection_ = ScheduleError::None;
  if (strcmp(lastPlanId_, gReceived.planId) != 0) {
    logf("API", "schedule received: plan=%s slots=%u", gReceived.planId[0] ? gReceived.planId : "none",
         gReceived.slotTotal());
    strlcpy(lastPlanId_, gReceived.planId, sizeof(lastPlanId_));
  }
  shared_.postSchedule(gReceived);
}

bool SyncService::batchAccepted(const char* what, const HttpResponse& response, uint32_t count) {
  status_.lastHttpCode = response.code;
  if (response.code >= 200 && response.code < 300) {
    status_.serverOk = true;
    status_.lastUploadEpoch = nowEpoch();
    JsonDocument doc;
    if (!deserializeJson(doc, response.body)) {
      logf("SYNC", "%s: sent %lu, stored %d, duplicates %d", what, static_cast<unsigned long>(count),
           doc["inserted"] | 0, doc["duplicates"] | 0);
    }
    return true;
  }
  if (response.code == 400 || response.code == 422) {
    // the server will never accept this batch; keeping it would block the log forever
    logf("ERROR", "%s rejected (%d), dropping %lu records: %s", what, response.code,
         static_cast<unsigned long>(count), response.body.substring(0, 120).c_str());
    return true;
  }
  status_.serverOk = false;
  logf("SYNC", "%s upload failed (%d); %lu records stay in the local log", what, response.code,
       static_cast<unsigned long>(count));
  return false;
}

void SyncService::uploadTelemetry() {
  for (uint8_t round = 0; round < kMaxBatchesPerCycle; ++round) {
    const uint32_t count = telemetry_.peek(gTelemetryBatch, kTelemetryBatch);
    if (count == 0) return;

    JsonDocument doc;
    JsonArray items = doc["items"].to<JsonArray>();
    char iso[24];
    for (uint32_t i = 0; i < count; ++i) {
      const TelemetryRecord& record = gTelemetryBatch[i];
      JsonObject item = items.add<JsonObject>();
      formatIsoUtc(record.epoch, iso, sizeof(iso));
      item["measured_at"] = iso;
      item["voltage_v"] = record.busVoltageV;
      item["current_a"] = record.busCurrentA;
      if (!isnan(record.illuminanceLux)) item["illuminance_lux"] = record.illuminanceLux;
      if (!isnan(record.storageSocPct)) item["storage_soc_pct"] = record.storageSocPct;
      JsonArray channels = item["channels"].to<JsonArray>();
      for (uint8_t channel = 0; channel < kChannelCount; ++channel) {
        JsonObject reading = channels.add<JsonObject>();
        reading["channel_no"] = channel;
        reading["voltage_v"] = record.channelVoltageV[channel];
        reading["current_a"] = record.channelCurrentA[channel];
        reading["is_on"] = ((record.channelOnMask >> channel) & 1) != 0;
      }
    }
    String body;
    serializeJson(doc, body);
    if (!batchAccepted("telemetry", api_.post("/telemetry", body), count)) return;
    telemetry_.pop(count);
  }
}

void SyncService::uploadEvents() {
  RingFile<NodeEvent>& queue = journal_.queue();
  for (uint8_t round = 0; round < kMaxBatchesPerCycle; ++round) {
    const uint32_t count = queue.peek(gEventBatch, kEventBatch);
    if (count == 0) return;

    JsonDocument doc;
    JsonArray items = doc["items"].to<JsonArray>();
    char iso[24];
    for (uint32_t i = 0; i < count; ++i) {
      const NodeEvent& event = gEventBatch[i];
      JsonObject item = items.add<JsonObject>();
      formatIsoUtc(event.epoch, iso, sizeof(iso));
      item["occurred_at"] = iso;
      item["kind"] = eventKindName(event.kind);
      item["channel_no"] = static_cast<int>(event.channel);
      addDetails(item["details"].to<JsonObject>(), event);
    }
    String body;
    serializeJson(doc, body);
    if (!batchAccepted("events", api_.post("/nodes/self/events", body), count)) return;
    queue.pop(count);
  }
}
