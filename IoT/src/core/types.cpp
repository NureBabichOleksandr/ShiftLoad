#include "core/types.h"

#include <stdio.h>

const char* eventKindName(EventKind kind) {
  switch (kind) {
    case EventKind::Boot: return "boot";
    case EventKind::ScheduleApplied: return "schedule_applied";
    case EventKind::ScheduleRejected: return "schedule_rejected";
    case EventKind::ScheduleExpired: return "schedule_expired";
    case EventKind::SwitchVerified: return "switch_verified";
    case EventKind::SwitchFailed: return "switch_failed";
    case EventKind::LimitTripped: return "limit_tripped";
    case EventKind::LimitCleared: return "limit_cleared";
    case EventKind::ConfigChanged: return "config_changed";
  }
  return "unknown";
}

const char* limitReasonName(LimitReason reason) {
  switch (reason) {
    case LimitReason::None: return "none";
    case LimitReason::Overcurrent: return "overcurrent";
    case LimitReason::ChannelOvercurrent: return "channel_overcurrent";
    case LimitReason::Undervoltage: return "undervoltage";
  }
  return "unknown";
}

void describeEvent(const NodeEvent& event, char* out, size_t size) {
  const char* name = eventKindName(event.kind);
  switch (event.kind) {
    case EventKind::SwitchVerified:
    case EventKind::SwitchFailed:
      snprintf(out, size, "%s ch=%d -> %s expected=%.3fA measured=%.3fA", name, event.channel,
               event.flag ? "ON" : "OFF", event.value1, event.value2);
      break;
    case EventKind::LimitTripped:
    case EventKind::LimitCleared:
      snprintf(out, size, "%s ch=%d reason=%s value=%.3f threshold=%.3f", name, event.channel,
               limitReasonName(static_cast<LimitReason>(event.flag)), event.value1, event.value2);
      break;
    case EventKind::ScheduleApplied:
    case EventKind::ScheduleExpired:
      snprintf(out, size, "%s plan=%s slots=%.0f", name, event.note, event.value1);
      break;
    case EventKind::ScheduleRejected:
      snprintf(out, size, "%s error=%s", name, event.note);
      break;
    case EventKind::Boot:
      snprintf(out, size, "%s fw=%s reset_reason=%lu", name, event.note,
               static_cast<unsigned long>(event.aux));
      break;
    case EventKind::ConfigChanged:
      snprintf(out, size, "%s setting=%s", name, event.note);
      break;
  }
}
