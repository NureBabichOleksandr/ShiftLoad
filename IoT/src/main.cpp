// ShiftLoad IoT node: measures the loads of the stand, follows the accepted schedule, enforces
// local limits, verifies every switching action and syncs telemetry and events with the server.
//
// Core 1 (this loop): CLI, measuring every 500 ms, limits, schedule execution, local log.
// Core 0 (SyncService): Wi-Fi, NTP and HTTP, so network delays never hold back the limits.

#include <Arduino.h>
#include <LittleFS.h>
#include <esp_log.h>
#include <esp_system.h>

#include "app/log.h"
#include "app/node_context.h"
#include "app/shared_state.h"
#include "config/config_cli.h"
#include "config/config_store.h"
#include "core/aggregator.h"
#include "core/event_journal.h"
#include "core/limit_guard.h"
#include "core/ring_file.h"
#include "core/sampler.h"
#include "core/schedule_executor.h"
#include "core/switch_verifier.h"
#include "core/time_utils.h"
#include "hal/gpio_channel_driver.h"
#include "net/api_client.h"
#include "net/sync_service.h"
#include "net/wifi_manager.h"
#include "node_defaults.h"
#include "power/power_manager.h"
#include "sim/sim_light_sensor.h"
#include "sim/sim_power_bus.h"
#include "sim/sim_storage_source.h"

namespace {
constexpr uint32_t kSampleIntervalMs = 500;
constexpr uint32_t kMonitorIntervalMs = 5000;
constexpr uint32_t kSettingsRefreshMs = 5000;
constexpr uint32_t kTelemetryCapacity = 4320;  // 72 h of one-minute records
constexpr uint32_t kEventCapacity = 1000;
constexpr float kFullSunLux = 100000.0f;

ConfigStore config;
SharedState shared;
GpioChannelDriver driver(kChannelPins);
SimPowerBus powerBus(driver, PIN_SUPPLY_SENSE);
SimLightSensor lightSensor(PIN_LIGHT_SENSOR);
SimStorageSource storage;
RingFile<TelemetryRecord> telemetryLog("/telemetry.bin", kTelemetryCapacity);
RingFile<NodeEvent> eventLog("/events.bin", kEventCapacity);
EventJournal journal(eventLog);
LimitGuard guard(journal);
SwitchVerifier verifier(journal);
ScheduleExecutor executor(driver, verifier, journal);
Sampler sampler(powerBus, lightSensor, storage);
Aggregator aggregator;
PowerManager power;
WifiManager wifi;
ApiClient api;
SyncService syncService(config, shared, journal, telemetryLog, wifi, api, power);

Sample lastSample{};
bool monitorEnabled = true;
NodeContext context{config,  shared,       journal,  guard,   verifier,   executor,
                    telemetryLog, power,   powerBus, storage, lastSample, monitorEnabled};
ConfigCli console(context);

Schedule incomingSchedule;
uint32_t lastSampleMs = 0;
uint32_t lastMonitorMs = 0;
uint32_t lastSettingsMs = 0;
bool bootReported = false;
float pvPeakW = DEFAULT_PV_PEAK_W;

void refreshSettings() {
  const NodeConfig cfg = config.snapshot();
  guard.setSettings(LimitSettings{cfg.undervoltageV, cfg.currentLimitMa});
  pvPeakW = cfg.pvPeakW;
}

void applySchedule(const Schedule& schedule, bool fromServer) {
  if (!executor.apply(schedule)) return;
  for (uint8_t channel = 0; channel < kChannelCount; ++channel) {
    const ChannelPlan& plan = schedule.channels[channel];
    powerBus.setLoadPower(channel, plan.configured ? plan.declaredPowerW : 0.0f);
  }
  if (fromServer && !config.saveSchedule(schedule)) logf("ERROR", "schedule cache write failed");
  logf("SCHED", "%s schedule active: plan=%s slots=%u", fromServer ? "new" : "cached",
       schedule.planId[0] ? schedule.planId : "none", schedule.slotTotal());
  journal.emit(EventKind::ScheduleApplied, -1, fromServer ? 1 : 0, schedule.slotTotal(), 0.0f,
               schedule.expiresAt, schedule.planId[0] ? schedule.planId : "none");
}

void pollFaultButton() {
  static int lastLevel = HIGH;
  static uint32_t lastChangeMs = 0;
  const int level = digitalRead(PIN_FAULT_BUTTON);
  if (level == lastLevel || millis() - lastChangeMs < 50) return;
  lastChangeMs = millis();
  lastLevel = level;
  if (level != LOW) return;
  const bool inject = powerBus.faultChannel() != 0;
  powerBus.setFaultChannel(inject ? 0 : -1);
  logf("SIM", inject ? "fault button: overload injected on ch=0" : "fault button: overload cleared");
}

void controlStep(uint32_t nowMs) {
  const uint32_t epoch = nowEpoch();
  if (!bootReported && epoch != 0) {
    bootReported = true;
    journal.emit(EventKind::Boot, -1, 0, 0.0f, 0.0f, static_cast<uint32_t>(esp_reset_reason()),
                 FW_VERSION);
  }

  powerBus.update();
  const float generationW = lastSample.illuminanceLux / kFullSunLux * pvPeakW;
  storage.tick(kSampleIntervalMs / 1000.0f, generationW, powerBus.loadPowerW());

  const Sample sample = sampler.take(epoch);
  float expectedOnA[kChannelCount];
  executor.expectedOnCurrents(sample.busVoltageV, expectedOnA);
  guard.evaluate(sample, expectedOnA, nowMs);
  verifier.check(sample, expectedOnA, nowMs);
  executor.tick(epoch, guard, nowMs);
  lastSample = sample;

  TelemetryRecord record;
  if (aggregator.add(sample, record) && !telemetryLog.push(record)) {
    logf("ERROR", "telemetry log write failed");
  }
}

void printMonitorLine() {
  const Sample& s = lastSample;
  logf("MEAS", "line %.1f V %.2f A | light %.0f lux (gen %.1f W) | storage %.1f %% | "
       "ch0..3 %s%s%s%s A=[%.3f %.3f %.3f %.3f]",
       s.busVoltageV, s.busCurrentA, s.illuminanceLux, s.illuminanceLux / kFullSunLux * pvPeakW,
       s.storageSocPct, s.channels[0].isOn ? "1" : "0", s.channels[1].isOn ? "1" : "0",
       s.channels[2].isOn ? "1" : "0", s.channels[3].isOn ? "1" : "0", s.channels[0].currentA,
       s.channels[1].currentA, s.channels[2].currentA, s.channels[3].currentA);
}
}

void setup() {
  Serial.begin(115200);
  logBegin();
  Serial.println();
  logf("BOOT", "ShiftLoad node fw %s, reset reason %d", FW_VERSION,
       static_cast<int>(esp_reset_reason()));
  randomSeed(esp_random());

  // the first mount of a blank flash fails by design and is then formatted; hide that noise
  esp_log_level_set("esp_littlefs", ESP_LOG_NONE);
  const bool fsReady = LittleFS.begin(true);
  esp_log_level_set("esp_littlefs", ESP_LOG_ERROR);
  if (!fsReady) logf("ERROR", "LittleFS mount failed: local log disabled");
  telemetryLog.begin();
  eventLog.begin();
  journal.begin();
  shared.begin();
  config.begin();
  refreshSettings();
  const NodeConfig cfg = config.snapshot();

  driver.begin();  // all loads off until the schedule says otherwise
  powerBus.begin();
  lightSensor.begin();
  storage.configure(cfg.storageCapacityWh, DEFAULT_STORAGE_SOC_PCT);
  pinMode(PIN_FAULT_BUTTON, INPUT_PULLUP);

  if (config.loadSchedule(incomingSchedule)) {
    applySchedule(incomingSchedule, false);
  } else {
    logf("SCHED", "no cached schedule: loads stay in their safe state");
  }
  logf("LOG", "local log: %lu telemetry records, %lu events waiting for upload",
       static_cast<unsigned long>(telemetryLog.size()),
       static_cast<unsigned long>(eventLog.size()));

  power.apply(cfg.powerMode);
  syncService.start();
  console.begin();
}

void loop() {
  console.poll();
  pollFaultButton();
  if (shared.takeSchedule(incomingSchedule)) applySchedule(incomingSchedule, true);

  const uint32_t nowMs = millis();
  if (nowMs - lastSettingsMs >= kSettingsRefreshMs) {
    lastSettingsMs = nowMs;
    refreshSettings();
  }
  if (nowMs - lastSampleMs >= kSampleIntervalMs) {
    lastSampleMs = nowMs;
    controlStep(nowMs);
  }
  if (monitorEnabled && nowMs - lastMonitorMs >= kMonitorIntervalMs) {
    lastMonitorMs = nowMs;
    printMonitorLine();
  }
  vTaskDelay(1);
}
