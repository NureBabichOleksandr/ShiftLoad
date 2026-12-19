#pragma once

#include "hal/hal.h"

// Simulated compatible external storage source. Its charge follows the energy balance of the
// stand: SoC += (P_generation - P_load) * dt / capacity. The node only reads it (IStorageSource);
// tick() belongs to the simulated world, not to the node logic.
class SimStorageSource : public IStorageSource {
 public:
  void configure(float capacityWh, float socPct);
  void tick(float dtSeconds, float generationW, float loadW);
  StorageStatus read() override;

 private:
  float capacityWh_ = 100.0f;
  float socPct_ = 60.0f;
  float powerW_ = 0.0f;
  float energyWh_ = 0.0f;
};
