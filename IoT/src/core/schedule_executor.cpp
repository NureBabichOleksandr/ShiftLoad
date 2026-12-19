#include "core/schedule_executor.h"

#include <string.h>

#include "app/log.h"

ScheduleExecutor::ScheduleExecutor(IChannelDriver& driver, SwitchVerifier& verifier,
                                   EventJournal& journal)
    : driver_(driver), verifier_(verifier), journal_(journal) {}

bool ScheduleExecutor::apply(const Schedule& schedule) {
  if (loaded_ && memcmp(&schedule_, &schedule, sizeof(Schedule)) == 0) return false;
  schedule_ = schedule;
  loaded_ = true;
  expiredReported_ = false;
  return true;
}

void ScheduleExecutor::expectedOnCurrents(float busVoltageV, float out[kChannelCount]) const {
  for (uint8_t channel = 0; channel < kChannelCount; ++channel) {
    const ChannelPlan& plan = schedule_.channels[channel];
    out[channel] = (loaded_ && plan.configured && busVoltageV > 0.5f)
                       ? plan.declaredPowerW / busVoltageV
                       : 0.0f;
  }
}

void ScheduleExecutor::tick(uint32_t epoch, const LimitGuard& guard, uint32_t nowMs) {
  if (loaded_ && epoch != 0 && schedule_.expired(epoch) && !expiredReported_) {
    expiredReported_ = true;
    journal_.emit(EventKind::ScheduleExpired, -1, 0, schedule_.slotTotal(), 0.0f,
                  schedule_.expiresAt, schedule_.planId);
  }

  for (uint8_t channel = 0; channel < kChannelCount; ++channel) {
    bool desired = loaded_ && schedule_.stateAt(channel, epoch);
    const char* reason;
    if (guard.blocked(channel)) {
      desired = false;
      reason = "local limit";
    } else if (!loaded_ || !schedule_.channels[channel].configured) {
      reason = "no load configured";
    } else if (schedule_.activeSlot(channel, epoch) != nullptr) {
      reason = "schedule slot";
    } else {
      reason = epoch == 0 ? "safe state (clock not synced)" : "safe state";
    }

    if (driver_.get(channel) != desired) {
      driver_.set(channel, desired);
      verifier_.onSwitch(channel, desired, nowMs);
      logf("SWITCH", "ch=%u -> %s (%s)", channel, desired ? "ON" : "OFF", reason);
    }
  }
}
