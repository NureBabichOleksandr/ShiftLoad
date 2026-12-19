#include "power/power_manager.h"

#include <WiFi.h>
#include <esp_wifi.h>

#include "app/log.h"

void PowerManager::apply(PowerMode mode) {
  mode_ = mode;
  const uint32_t mhz = mode == PowerMode::Eco ? 80 : 240;
  setCpuFrequencyMhz(mhz);
  applyWifiSleep();
  logf("POWER", "mode=%s cpu=%lu MHz wifi_sleep=%s", powerModeName(mode),
       static_cast<unsigned long>(getCpuFrequencyMhz()), mode == PowerMode::Eco ? "max" : "off");
}

void PowerManager::applyWifiSleep() {
  if (WiFi.getMode() == WIFI_MODE_NULL) return;
  esp_wifi_set_ps(mode_ == PowerMode::Eco ? WIFI_PS_MAX_MODEM : WIFI_PS_NONE);
}

uint16_t PowerManager::uploadIntervalS(PowerMode mode, uint16_t configuredS) {
  if (mode != PowerMode::Eco) return configuredS;
  return configuredS * 5 > 300 ? configuredS * 5 : 300;
}
