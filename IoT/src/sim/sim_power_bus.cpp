#include "sim/sim_power_bus.h"

#include <Arduino.h>
#include <math.h>

namespace {
constexpr float kSupplyMinV = 160.0f;
constexpr float kSupplyMaxV = 250.0f;
constexpr float kInternalOhm = 0.4f;
constexpr float kLeakageA = 0.002f;
constexpr float kFaultFactor = 3.0f;
constexpr float kCurrentNoise = 0.02f;
constexpr float kVoltageNoise = 0.002f;

float noise(float amplitude) {
  return (static_cast<float>(random(-1000, 1001)) / 1000.0f) * amplitude;
}
}

SimPowerBus::SimPowerBus(const IChannelDriver& driver, uint8_t supplyPin)
    : driver_(driver), supplyPin_(supplyPin) {}

void SimPowerBus::begin() {
  pinMode(supplyPin_, INPUT);
  update();
}

void SimPowerBus::setLoadPower(uint8_t channel, float watts) {
  if (channel < kChannelCount) loadW_[channel] = watts > 0 ? watts : 0;
}

void SimPowerBus::setFaultChannel(int8_t channel) {
  fault_ = (channel >= 0 && channel < kChannelCount) ? channel : -1;
}

void SimPowerBus::setStuckChannel(int8_t channel) {
  stuck_ = (channel >= 0 && channel < kChannelCount) ? channel : -1;
}

float SimPowerBus::drawW(uint8_t channel) const {
  if (!driver_.get(channel) || channel == stuck_) return 0.0f;
  return channel == fault_ ? loadW_[channel] * kFaultFactor : loadW_[channel];
}

float SimPowerBus::loadPowerW() const {
  float total = 0.0f;
  for (uint8_t channel = 0; channel < kChannelCount; ++channel) total += drawW(channel);
  return total;
}

void SimPowerBus::update() {
  const float position = analogRead(supplyPin_) / 4095.0f;
  supplyV_ = kSupplyMinV + position * (kSupplyMaxV - kSupplyMinV);

  const float totalW = loadPowerW();
  const float discriminant = supplyV_ * supplyV_ - 4.0f * kInternalOhm * totalW;
  // a supply that cannot deliver the load collapses to half its voltage
  busV_ = discriminant > 0 ? (supplyV_ + sqrtf(discriminant)) / 2.0f : supplyV_ / 2.0f;

  busA_ = 0.0f;
  for (uint8_t channel = 0; channel < kChannelCount; ++channel) {
    const float watts = drawW(channel);
    channelA_[channel] = watts > 0 ? watts / busV_ * (1.0f + noise(kCurrentNoise)) : kLeakageA;
    busA_ += channelA_[channel];
  }
}

bool SimPowerBus::readChannel(uint8_t channel, ChannelReading& out) {
  if (channel >= kChannelCount) return false;
  out.voltageV = busV_ * (1.0f + noise(kVoltageNoise));
  out.currentA = channelA_[channel];
  out.isOn = driver_.get(channel);
  return true;
}

bool SimPowerBus::readBus(float& voltageV, float& currentA) {
  voltageV = busV_ * (1.0f + noise(kVoltageNoise));
  currentA = busA_;
  return true;
}
