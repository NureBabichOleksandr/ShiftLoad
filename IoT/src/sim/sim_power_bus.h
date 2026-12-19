#pragma once

#include "hal/hal.h"

// Power-supply simulator of one household at real scale: one meter per appliance channel and
// one on the common line. RMS values, power factor 1. Nothing physical runs at mains voltage:
// the GPIO outputs only drive relay indicators (LEDs in Wokwi).
//
// Physics:
//   supply   grid voltage V_sup from the potentiometer, mapped to 160..250 V (nominal 230 V)
//   loads    an appliance that is on draws its declared power: I = P / V_line
//   wiring   line impedance R_line, so V_line = V_sup - I_total * R_line; solved exactly:
//            V_line = (V_sup + sqrt(V_sup^2 - 4 * R_line * P_total)) / 2
//   faults   "fault" channel draws 3x its power (short / failing appliance),
//            "stuck" channel draws nothing although its relay is on (broken contactor)
class SimPowerBus : public IPowerMeter {
 public:
  SimPowerBus(const IChannelDriver& driver, uint8_t supplyPin);
  void begin();

  void setLoadPower(uint8_t channel, float watts);
  void setFaultChannel(int8_t channel);
  int8_t faultChannel() const { return fault_; }
  void setStuckChannel(int8_t channel);
  int8_t stuckChannel() const { return stuck_; }

  void update();
  float supplyVoltage() const { return supplyV_; }
  float loadPowerW() const;

  bool readChannel(uint8_t channel, ChannelReading& out) override;
  bool readBus(float& voltageV, float& currentA) override;

 private:
  float drawW(uint8_t channel) const;

  const IChannelDriver& driver_;
  uint8_t supplyPin_;
  float loadW_[kChannelCount] = {};
  volatile int8_t fault_ = -1;
  volatile int8_t stuck_ = -1;
  float supplyV_ = 230.0f;
  float busV_ = 230.0f;
  float busA_ = 0.0f;
  float channelA_[kChannelCount] = {};
};
