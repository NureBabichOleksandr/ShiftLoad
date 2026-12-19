#include "core/switch_verifier.h"

#include <math.h>

namespace {
constexpr uint32_t kSettleMs = 300;
constexpr float kOnTolerance = 0.30f;
constexpr float kOffMaxA = 0.020f;
}

SwitchVerifier::SwitchVerifier(EventJournal& journal) : journal_(journal) {}

void SwitchVerifier::onSwitch(uint8_t channel, bool on, uint32_t nowMs) {
  if (channel >= kChannelCount) return;
  pending_[channel] = true;
  target_[channel] = on;
  switchedAt_[channel] = nowMs;
}

void SwitchVerifier::check(const Sample& sample, const float expectedOnA[kChannelCount],
                           uint32_t nowMs) {
  for (uint8_t channel = 0; channel < kChannelCount; ++channel) {
    if (!pending_[channel] || nowMs - switchedAt_[channel] < kSettleMs) continue;
    const ChannelReading& reading = sample.channels[channel];
    if (reading.isOn != target_[channel]) continue;

    pending_[channel] = false;
    const float expected = target_[channel] ? expectedOnA[channel] : 0.0f;
    const bool ok = target_[channel]
                        ? fabsf(reading.currentA - expected) <= expected * kOnTolerance
                        : reading.currentA < kOffMaxA;
    if (ok) {
      ++verified_;
    } else {
      ++failed_;
    }
    journal_.emit(ok ? EventKind::SwitchVerified : EventKind::SwitchFailed, channel,
                  target_[channel] ? 1 : 0, expected, reading.currentA);
  }
}
