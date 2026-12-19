#pragma once

#include "app/shared_state.h"
#include "config/config_store.h"
#include "core/event_journal.h"
#include "core/limit_guard.h"
#include "core/ring_file.h"
#include "core/schedule_executor.h"
#include "core/switch_verifier.h"
#include "power/power_manager.h"
#include "sim/sim_power_bus.h"
#include "sim/sim_storage_source.h"

struct NodeContext {
  ConfigStore& config;
  SharedState& shared;
  EventJournal& journal;
  LimitGuard& guard;
  SwitchVerifier& verifier;
  ScheduleExecutor& executor;
  RingFile<TelemetryRecord>& telemetry;
  PowerManager& power;
  SimPowerBus& powerBus;
  SimStorageSource& storage;
  const Sample& lastSample;
  bool& monitorEnabled;
};
