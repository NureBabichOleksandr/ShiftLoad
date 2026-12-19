#include "core/sampler.h"

#include <math.h>

Sampler::Sampler(IPowerMeter& meter, ILightSensor& light, IStorageSource& storage)
    : meter_(meter), light_(light), storage_(storage) {}

Sample Sampler::take(uint32_t epoch) {
  Sample sample{};
  sample.epoch = epoch;
  if (!meter_.readBus(sample.busVoltageV, sample.busCurrentA)) {
    sample.busVoltageV = NAN;
    sample.busCurrentA = NAN;
  }
  for (uint8_t channel = 0; channel < kChannelCount; ++channel) {
    if (!meter_.readChannel(channel, sample.channels[channel])) {
      sample.channels[channel] = ChannelReading{NAN, NAN, false};
    }
  }
  sample.illuminanceLux = light_.readLux();
  const StorageStatus storage = storage_.read();
  sample.storageSocPct = storage.ok ? storage.socPct : NAN;
  return sample;
}
