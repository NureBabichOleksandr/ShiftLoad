#include "core/schedule.h"

#include <stdlib.h>
#include <string.h>

#include "core/time_utils.h"

const Slot* Schedule::activeSlot(uint8_t channel, uint32_t epoch) const {
  if (channel >= kChannelCount || epoch == 0) return nullptr;
  const ChannelPlan& plan = channels[channel];
  for (uint8_t i = 0; i < plan.slotCount; ++i) {
    const Slot& slot = plan.slots[i];
    if (epoch >= slot.start && epoch < slot.end) return &slot;
  }
  return nullptr;
}

bool Schedule::stateAt(uint8_t channel, uint32_t epoch) const {
  if (channel >= kChannelCount) return false;
  const ChannelPlan& plan = channels[channel];
  if (!plan.configured) return false;
  const Slot* slot = activeSlot(channel, epoch);
  return slot != nullptr ? slot->on : plan.safeOn;
}

uint16_t Schedule::slotTotal() const {
  uint16_t total = 0;
  for (const ChannelPlan& plan : channels) total += plan.slotCount;
  return total;
}

const char* scheduleErrorName(ScheduleError error) {
  switch (error) {
    case ScheduleError::None: return "none";
    case ScheduleError::BadJson: return "bad_json";
    case ScheduleError::ChannelNotWired: return "channel_not_wired";
    case ScheduleError::DuplicateChannel: return "duplicate_channel";
    case ScheduleError::TooManySlots: return "too_many_slots";
    case ScheduleError::BadTime: return "bad_time";
    case ScheduleError::BadInterval: return "bad_interval";
    case ScheduleError::Overlap: return "overlap";
  }
  return "unknown";
}

static float readNumber(JsonVariantConst value) {
  if (value.is<const char*>()) return static_cast<float>(atof(value.as<const char*>()));
  return value.as<float>();
}

ScheduleError parseSchedule(JsonVariantConst root, Schedule& out) {
  memset(&out, 0, sizeof(out));
  if (!root.is<JsonObjectConst>()) return ScheduleError::BadJson;
  strlcpy(out.planId, root["plan_id"] | "", sizeof(out.planId));

  JsonArrayConst devices = root["devices"].as<JsonArrayConst>();
  if (devices.isNull()) return ScheduleError::BadJson;

  for (JsonObjectConst device : devices) {
    const int channel = device["channel_no"] | -1;
    if (channel < 0 || channel >= kChannelCount) return ScheduleError::ChannelNotWired;
    ChannelPlan& plan = out.channels[channel];
    if (plan.configured) return ScheduleError::DuplicateChannel;
    plan.configured = true;
    plan.declaredPowerW = readNumber(device["declared_power_w"]);
    plan.safeOn = strcmp(device["safe_state"] | "off", "on") == 0;

    JsonArrayConst slots = device["slots"].as<JsonArrayConst>();
    if (slots.size() > kMaxSlotsPerChannel) return ScheduleError::TooManySlots;
    for (JsonObjectConst item : slots) {
      Slot slot{};
      if (!parseIsoUtc(item["start_at"] | "", slot.start) ||
          !parseIsoUtc(item["end_at"] | "", slot.end)) {
        return ScheduleError::BadTime;
      }
      if (slot.end <= slot.start) return ScheduleError::BadInterval;
      slot.on = strcmp(item["state"] | "off", "on") == 0;
      uint8_t position = plan.slotCount;
      while (position > 0 && plan.slots[position - 1].start > slot.start) {
        plan.slots[position] = plan.slots[position - 1];
        --position;
      }
      plan.slots[position] = slot;
      ++plan.slotCount;
    }
    for (uint8_t i = 0; i < plan.slotCount; ++i) {
      if (i > 0 && plan.slots[i].start < plan.slots[i - 1].end) return ScheduleError::Overlap;
      if (plan.slots[i].end > out.expiresAt) out.expiresAt = plan.slots[i].end;
    }
  }
  return ScheduleError::None;
}
