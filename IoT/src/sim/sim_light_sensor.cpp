#include "sim/sim_light_sensor.h"

#include <Arduino.h>
#include <math.h>

namespace {
// must match the "gamma" and "rl10" attributes of the photoresistor in diagram.json
constexpr float kGamma = 0.7f;
constexpr float kRl10KOhm = 50.0f;
constexpr float kSupplyV = 3.3f;
constexpr float kSeriesOhm = 10000.0f;
constexpr float kMaxLux = 100000.0f;
}

SimLightSensor::SimLightSensor(uint8_t pin) : pin_(pin) {}

void SimLightSensor::begin() { pinMode(pin_, INPUT); }

float SimLightSensor::readLux() {
  const float voltage = analogRead(pin_) / 4095.0f * kSupplyV;
  if (voltage >= kSupplyV - 0.001f) return 0.0f;
  if (voltage <= 0.0f) return kMaxLux;
  const float resistance = kSeriesOhm * voltage / (kSupplyV - voltage);
  const float lux = powf(kRl10KOhm * 1000.0f * powf(10.0f, kGamma) / resistance, 1.0f / kGamma);
  if (!isfinite(lux) || lux > kMaxLux) return kMaxLux;
  return lux;
}
