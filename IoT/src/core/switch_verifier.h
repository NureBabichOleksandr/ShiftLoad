#pragma once

#include "core/event_journal.h"
#include "core/types.h"

// Confirms every switching action by the channel meter. After a settle time the measured
// current must match the expectation: ON within +-30 % of P / V_bus, OFF below 20 mA.
// The result is logged as switch_verified or switch_failed.
class SwitchVerifier {
 public:
  explicit SwitchVerifier(EventJournal& journal);
  void onSwitch(uint8_t channel, bool on, uint32_t nowMs);
  void check(const Sample& sample, const float expectedOnA[kChannelCount], uint32_t nowMs);

  uint32_t verified() const { return verified_; }
  uint32_t failed() const { return failed_; }

 private:
  EventJournal& journal_;
  bool pending_[kChannelCount] = {};
  bool target_[kChannelCount] = {};
  uint32_t switchedAt_[kChannelCount] = {};
  uint32_t verified_ = 0;
  uint32_t failed_ = 0;
};
