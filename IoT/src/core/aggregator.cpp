#include "core/aggregator.h"

#include <math.h>

bool Aggregator::add(const Sample& sample, TelemetryRecord& out) {
  if (sample.epoch == 0 || isnan(sample.busVoltageV)) return false;
  const uint32_t bucket = sample.epoch / 60 * 60;
  bool closed = false;
  if (count_ > 0 && bucket != bucket_) {
    finish(out);
    closed = true;
  }
  if (count_ == 0 || closed) reset(bucket);

  ++count_;
  busV_ += sample.busVoltageV;
  busA_ += sample.busCurrentA;
  if (!isnan(sample.illuminanceLux)) {
    lux_ += sample.illuminanceLux;
    ++luxCount_;
  }
  if (!isnan(sample.storageSocPct)) {
    soc_ += sample.storageSocPct;
    ++socCount_;
  }
  onMask_ = 0;
  for (uint8_t channel = 0; channel < kChannelCount; ++channel) {
    channelV_[channel] += sample.channels[channel].voltageV;
    channelA_[channel] += sample.channels[channel].currentA;
    if (sample.channels[channel].isOn) onMask_ |= 1 << channel;
  }
  return closed;
}

void Aggregator::reset(uint32_t bucket) {
  bucket_ = bucket;
  count_ = luxCount_ = socCount_ = 0;
  busV_ = busA_ = lux_ = soc_ = 0;
  for (uint8_t channel = 0; channel < kChannelCount; ++channel) {
    channelV_[channel] = channelA_[channel] = 0;
  }
}

void Aggregator::finish(TelemetryRecord& out) const {
  out.epoch = bucket_;
  out.busVoltageV = static_cast<float>(busV_ / count_);
  out.busCurrentA = static_cast<float>(busA_ / count_);
  out.illuminanceLux = luxCount_ ? static_cast<float>(lux_ / luxCount_) : NAN;
  out.storageSocPct = socCount_ ? static_cast<float>(soc_ / socCount_) : NAN;
  for (uint8_t channel = 0; channel < kChannelCount; ++channel) {
    out.channelVoltageV[channel] = static_cast<float>(channelV_[channel] / count_);
    out.channelCurrentA[channel] = static_cast<float>(channelA_[channel] / count_);
  }
  out.channelOnMask = onMask_;
}
