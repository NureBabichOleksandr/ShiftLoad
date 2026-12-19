#include "core/limit_guard.h"

namespace {
constexpr float kChannelTripRatio = 1.5f;
constexpr uint32_t kRetryMs = 30000;
constexpr float kUndervoltageHysteresisV = 4.0f;
constexpr uint8_t kRecoverSamples = 6;

bool reached(uint32_t nowMs, uint32_t deadlineMs) {
  return static_cast<int32_t>(nowMs - deadlineMs) >= 0;
}
}

LimitGuard::LimitGuard(EventJournal& journal) : journal_(journal) {}

bool LimitGuard::blocked(uint8_t channel) const {
  return nodeTrip_ != LimitReason::None ||
         (channel < kChannelCount && channelTrip_[channel] != LimitReason::None);
}

LimitReason LimitGuard::channelReason(uint8_t channel) const {
  return channel < kChannelCount ? channelTrip_[channel] : LimitReason::None;
}

void LimitGuard::evaluate(const Sample& sample, const float expectedOnA[kChannelCount],
                          uint32_t nowMs) {
  for (uint8_t channel = 0; channel < kChannelCount; ++channel) {
    const ChannelReading& reading = sample.channels[channel];
    if (channelTrip_[channel] == LimitReason::None) {
      const float threshold = expectedOnA[channel] * kChannelTripRatio;
      if (reading.isOn && expectedOnA[channel] > 0 && reading.currentA > threshold) {
        channelTrip_[channel] = LimitReason::ChannelOvercurrent;
        channelThreshold_[channel] = threshold;
        channelRetryAt_[channel] = nowMs + kRetryMs;
        journal_.emit(EventKind::LimitTripped, channel,
                      static_cast<uint8_t>(LimitReason::ChannelOvercurrent), reading.currentA,
                      threshold);
      }
    } else if (reached(nowMs, channelRetryAt_[channel])) {
      const LimitReason reason = channelTrip_[channel];
      channelTrip_[channel] = LimitReason::None;
      journal_.emit(EventKind::LimitCleared, channel, static_cast<uint8_t>(reason),
                    reading.currentA, channelThreshold_[channel]);
    }
  }

  const float busMa = sample.busCurrentA * 1000.0f;
  switch (nodeTrip_) {
    case LimitReason::None:
      if (sample.busVoltageV < settings_.undervoltageV) {
        nodeTrip_ = LimitReason::Undervoltage;
        recoverSamples_ = 0;
        journal_.emit(EventKind::LimitTripped, -1, static_cast<uint8_t>(nodeTrip_),
                      sample.busVoltageV, settings_.undervoltageV);
      } else if (busMa > settings_.totalLimitMa) {
        nodeTrip_ = LimitReason::Overcurrent;
        nodeRetryAt_ = nowMs + kRetryMs;
        journal_.emit(EventKind::LimitTripped, -1, static_cast<uint8_t>(nodeTrip_), busMa,
                      static_cast<float>(settings_.totalLimitMa));
      }
      break;
    case LimitReason::Undervoltage:
      if (sample.busVoltageV >= settings_.undervoltageV + kUndervoltageHysteresisV) {
        if (++recoverSamples_ >= kRecoverSamples) {
          nodeTrip_ = LimitReason::None;
          journal_.emit(EventKind::LimitCleared, -1,
                        static_cast<uint8_t>(LimitReason::Undervoltage), sample.busVoltageV,
                        settings_.undervoltageV);
        }
      } else {
        recoverSamples_ = 0;
      }
      break;
    default:
      if (reached(nowMs, nodeRetryAt_)) {
        const LimitReason reason = nodeTrip_;
        nodeTrip_ = LimitReason::None;
        journal_.emit(EventKind::LimitCleared, -1, static_cast<uint8_t>(reason), busMa,
                      static_cast<float>(settings_.totalLimitMa));
      }
      break;
  }
}
