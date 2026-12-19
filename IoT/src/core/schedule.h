#pragma once

#include <ArduinoJson.h>

#include "core/types.h"

struct Slot {
  uint32_t start;
  uint32_t end;
  bool on;
};

struct ChannelPlan {
  bool configured;
  bool safeOn;
  float declaredPowerW;
  uint8_t slotCount;
  Slot slots[kMaxSlotsPerChannel];
};

struct Schedule {
  char planId[40];
  uint32_t expiresAt;
  ChannelPlan channels[kChannelCount];

  const Slot* activeSlot(uint8_t channel, uint32_t epoch) const;
  bool stateAt(uint8_t channel, uint32_t epoch) const;
  bool expired(uint32_t epoch) const { return expiresAt != 0 && epoch >= expiresAt; }
  uint16_t slotTotal() const;
};

enum class ScheduleError : uint8_t {
  None,
  BadJson,
  ChannelNotWired,
  DuplicateChannel,
  TooManySlots,
  BadTime,
  BadInterval,
  Overlap,
};

const char* scheduleErrorName(ScheduleError error);

// Parses the body of GET /nodes/self/schedule and validates it against the node hardware.
ScheduleError parseSchedule(JsonVariantConst root, Schedule& out);
