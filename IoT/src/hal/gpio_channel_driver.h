#pragma once

#include "hal/hal.h"

class GpioChannelDriver : public IChannelDriver {
 public:
  explicit GpioChannelDriver(const uint8_t* pins);
  void begin();
  void set(uint8_t channel, bool on) override;
  bool get(uint8_t channel) const override;

 private:
  const uint8_t* pins_;
  volatile bool state_[kChannelCount] = {};
};
