#pragma once

#include <stddef.h>
#include <stdint.h>

constexpr uint8_t kChannelCount = 4;
constexpr uint8_t kMaxSlotsPerChannel = 48;

struct ChannelReading {
  float voltageV;
  float currentA;
  bool isOn;
};

struct Sample {
  uint32_t epoch;
  float busVoltageV;
  float busCurrentA;
  float illuminanceLux;
  float storageSocPct;
  ChannelReading channels[kChannelCount];
};

struct TelemetryRecord {
  uint32_t epoch;
  float busVoltageV;
  float busCurrentA;
  float illuminanceLux;
  float storageSocPct;
  float channelVoltageV[kChannelCount];
  float channelCurrentA[kChannelCount];
  uint8_t channelOnMask;
};

enum class EventKind : uint8_t {
  Boot,
  ScheduleApplied,
  ScheduleRejected,
  ScheduleExpired,
  SwitchVerified,
  SwitchFailed,
  LimitTripped,
  LimitCleared,
  ConfigChanged,
};

enum class LimitReason : uint8_t {
  None,
  Overcurrent,
  ChannelOvercurrent,
  Undervoltage,
};

// Event of the local log. The meaning of flag / value1 / value2 / aux depends on the kind:
//   switch_*        flag = target state (1 on), value1 = expected A, value2 = measured A
//   limit_*         flag = LimitReason, value1 = measured value, value2 = threshold
//   schedule_*      value1 = slot count, aux = expiry epoch, note = plan id / error
//   boot            aux = reset reason, note = firmware version
//   config_changed  note = setting name
struct NodeEvent {
  uint32_t epoch;
  EventKind kind;
  int8_t channel;  // -1 for node-wide events
  uint8_t flag;
  float value1;
  float value2;
  uint32_t aux;
  char note[16];
};

const char* eventKindName(EventKind kind);
const char* limitReasonName(LimitReason reason);
void describeEvent(const NodeEvent& event, char* out, size_t size);
