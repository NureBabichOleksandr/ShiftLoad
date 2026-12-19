#pragma once

#include "hal/hal.h"

class Sampler {
 public:
  Sampler(IPowerMeter& meter, ILightSensor& light, IStorageSource& storage);
  Sample take(uint32_t epoch);

 private:
  IPowerMeter& meter_;
  ILightSensor& light_;
  IStorageSource& storage_;
};
