#pragma once

#include "core/event_journal.h"
#include "core/limit_guard.h"
#include "core/schedule.h"
#include "core/switch_verifier.h"
#include "hal/hal.h"

// Executes the accepted schedule: the node never plans, it only follows the slots it received.
// Outside slots, after expiry and while the time is unknown each load is kept in its safe
// state; a channel blocked by a local limit is kept off.
class ScheduleExecutor {
 public:
  ScheduleExecutor(IChannelDriver& driver, SwitchVerifier& verifier, EventJournal& journal);

  bool apply(const Schedule& schedule);
  bool loaded() const { return loaded_; }
  const Schedule& schedule() const { return schedule_; }

  void tick(uint32_t epoch, const LimitGuard& guard, uint32_t nowMs);

  void expectedOnCurrents(float busVoltageV, float out[kChannelCount]) const;

 private:
  IChannelDriver& driver_;
  SwitchVerifier& verifier_;
  EventJournal& journal_;
  Schedule schedule_{};
  bool loaded_ = false;
  bool expiredReported_ = false;
};
