#pragma once

#include "app/shared_state.h"
#include "config/config_store.h"
#include "core/event_journal.h"
#include "core/ring_file.h"
#include "net/api_client.h"
#include "net/wifi_manager.h"
#include "power/power_manager.h"

// Network task on core 0, so slow HTTP calls never delay measuring and local limits on core 1.
//   GET  /nodes/self           node limit and identity (every 10 min)
//   GET  /nodes/self/schedule  accepted schedule (every `poll` s and after reconnecting)
//   POST /telemetry            one-minute records from the local log
//   POST /nodes/self/events    events from the local log
// Records leave the local log only after the server has accepted them (2xx); resending is safe
// because the server ignores duplicates.
class SyncService {
 public:
  SyncService(ConfigStore& config, SharedState& shared, EventJournal& journal,
              RingFile<TelemetryRecord>& telemetry, WifiManager& wifi, ApiClient& api,
              PowerManager& power);
  void start();

 private:
  static void taskEntry(void* self);
  void run();
  void publishStatus();
  bool fetchSelf();
  void fetchSchedule();
  void uploadTelemetry();
  void uploadEvents();
  bool batchAccepted(const char* what, const HttpResponse& response, uint32_t count);

  ConfigStore& config_;
  SharedState& shared_;
  EventJournal& journal_;
  RingFile<TelemetryRecord>& telemetry_;
  WifiManager& wifi_;
  ApiClient& api_;
  PowerManager& power_;

  NetStatus status_{};
  ScheduleError lastRejection_ = ScheduleError::None;
  char lastPlanId_[40] = {};
  bool keyWarned_ = false;
};
