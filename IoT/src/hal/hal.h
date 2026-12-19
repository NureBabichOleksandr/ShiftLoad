#pragma once

// Hardware abstraction of the stand. The core logic depends only on these interfaces, so the
// simulated drivers (src/sim) can be swapped for real INA219 / BH1750 drivers without changes.

#include "core/types.h"

class IChannelDriver {
 public:
  virtual ~IChannelDriver() = default;
  virtual void set(uint8_t channel, bool on) = 0;
  virtual bool get(uint8_t channel) const = 0;
};

class IPowerMeter {
 public:
  virtual ~IPowerMeter() = default;
  virtual bool readChannel(uint8_t channel, ChannelReading& out) = 0;
  virtual bool readBus(float& voltageV, float& currentA) = 0;
};

class ILightSensor {
 public:
  virtual ~ILightSensor() = default;
  virtual float readLux() = 0;
};

struct StorageStatus {
  bool ok;
  float socPct;
  float capacityWh;
  float powerW;
  float energyWh;
};

// External storage source. Read-only by design: the interface has no method that could
// send a command, change a mode or start charging / discharging.
class IStorageSource {
 public:
  virtual ~IStorageSource() = default;
  virtual StorageStatus read() = 0;
};
