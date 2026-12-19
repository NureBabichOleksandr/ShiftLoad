#include "sim/sim_storage_source.h"

#include <math.h>

void SimStorageSource::configure(float capacityWh, float socPct) {
  capacityWh_ = capacityWh > 0 ? capacityWh : 1.0f;
  socPct_ = fminf(fmaxf(socPct, 0.0f), 100.0f);
}

void SimStorageSource::tick(float dtSeconds, float generationW, float loadW) {
  float powerW = generationW - loadW;
  if ((powerW > 0 && socPct_ >= 100.0f) || (powerW < 0 && socPct_ <= 0.0f)) powerW = 0.0f;
  const float deltaWh = powerW * dtSeconds / 3600.0f;
  socPct_ = fminf(fmaxf(socPct_ + deltaWh / capacityWh_ * 100.0f, 0.0f), 100.0f);
  powerW_ = powerW;
  energyWh_ += fabsf(deltaWh);
}

StorageStatus SimStorageSource::read() {
  return StorageStatus{true, socPct_, capacityWh_, powerW_, energyWh_};
}
