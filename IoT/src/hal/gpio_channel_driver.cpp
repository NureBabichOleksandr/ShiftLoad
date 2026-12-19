#include "hal/gpio_channel_driver.h"

#include <Arduino.h>

GpioChannelDriver::GpioChannelDriver(const uint8_t* pins) : pins_(pins) {}

void GpioChannelDriver::begin() {
  for (uint8_t channel = 0; channel < kChannelCount; ++channel) {
    pinMode(pins_[channel], OUTPUT);
    digitalWrite(pins_[channel], LOW);
    state_[channel] = false;
  }
}

void GpioChannelDriver::set(uint8_t channel, bool on) {
  if (channel >= kChannelCount) return;
  digitalWrite(pins_[channel], on ? HIGH : LOW);
  state_[channel] = on;
}

bool GpioChannelDriver::get(uint8_t channel) const {
  return channel < kChannelCount && state_[channel];
}
