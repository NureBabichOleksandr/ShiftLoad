#pragma once

#include "hal/hal.h"

class SimLightSensor : public ILightSensor {
 public:
  explicit SimLightSensor(uint8_t pin);
  void begin();
  float readLux() override;

 private:
  uint8_t pin_;
};
