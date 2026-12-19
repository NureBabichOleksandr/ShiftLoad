#pragma once

#include "core/types.h"

// Averages the 500 ms samples into one-minute records aligned to the minute (UTC).
// Aligned timestamps make a resent record a duplicate the server ignores.
class Aggregator {
 public:
  bool add(const Sample& sample, TelemetryRecord& out);

 private:
  void reset(uint32_t bucket);
  void finish(TelemetryRecord& out) const;

  uint32_t bucket_ = 0;
  uint16_t count_ = 0;
  uint16_t luxCount_ = 0;
  uint16_t socCount_ = 0;
  double busV_ = 0, busA_ = 0, lux_ = 0, soc_ = 0;
  double channelV_[kChannelCount] = {};
  double channelA_[kChannelCount] = {};
  uint8_t onMask_ = 0;
};
