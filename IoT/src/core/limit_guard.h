#pragma once

#include "core/event_journal.h"
#include "core/types.h"

struct LimitSettings {
  float undervoltageV;
  uint32_t totalLimitMa;
};

// Local limits. They are checked on every sample (every 500 ms) without the server and win
// over any schedule: a blocked channel is kept off whatever the schedule says.
//   channel overcurrent  a load draws > 1.5x its expected current -> that channel off,
//                        retried after 30 s (trips again within a sample if the fault stays)
//   node overcurrent     bus current above the node limit -> all channels off, retried after 30 s
//   undervoltage         bus voltage below the minimum -> all channels off until the voltage
//                        stays above minimum + 4 V for 3 s
class LimitGuard {
 public:
  explicit LimitGuard(EventJournal& journal);
  void setSettings(const LimitSettings& settings) { settings_ = settings; }
  const LimitSettings& settings() const { return settings_; }

  void evaluate(const Sample& sample, const float expectedOnA[kChannelCount], uint32_t nowMs);

  bool blocked(uint8_t channel) const;
  LimitReason channelReason(uint8_t channel) const;
  LimitReason nodeReason() const { return nodeTrip_; }

 private:
  EventJournal& journal_;
  LimitSettings settings_{7.0f, 2000};
  LimitReason channelTrip_[kChannelCount] = {};
  float channelThreshold_[kChannelCount] = {};
  uint32_t channelRetryAt_[kChannelCount] = {};
  LimitReason nodeTrip_ = LimitReason::None;
  uint32_t nodeRetryAt_ = 0;
  uint8_t recoverSamples_ = 0;
};
