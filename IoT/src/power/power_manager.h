#pragma once

#include "config/config_store.h"

// Energy use of the node.
//   normal  CPU 240 MHz, Wi-Fi always awake, upload every `upload` seconds
//   eco     CPU 80 MHz, Wi-Fi modem sleep, upload at most every 5 minutes
// Measuring and local limits keep their 500 ms period in both modes.
class PowerManager {
 public:
  void apply(PowerMode mode);
  void applyWifiSleep();
  PowerMode mode() const { return mode_; }

  static uint16_t uploadIntervalS(PowerMode mode, uint16_t configuredS);

 private:
  volatile PowerMode mode_ = PowerMode::Normal;
};
