#pragma once

#include <Arduino.h>
#include <Preferences.h>

#include "core/schedule.h"

enum class PowerMode : uint8_t { Normal = 0, Eco = 1 };

const char* powerModeName(PowerMode mode);

struct NodeConfig {
  String wifiSsid;
  String wifiPass;
  String serverUrl;
  String deviceKey;
  uint16_t uploadIntervalS;
  uint16_t schedulePollS;
  float undervoltageV;
  uint32_t currentLimitMa;  // refreshed from GET /nodes/self, kept for offline work
  float pvPeakW;
  float storageCapacityWh;
  PowerMode powerMode;
};

class ConfigStore {
 public:
  bool begin();
  NodeConfig snapshot();

  bool set(const String& key, const String& value, String& error);
  void setCurrentLimitMa(uint32_t limitMa);
  void setPowerMode(PowerMode mode);
  void factoryReset();

  // Last accepted schedule, so the node keeps following it after a reboot without the server
  bool saveSchedule(const Schedule& schedule);
  bool loadSchedule(Schedule& schedule);
  void clearSchedule();

  static const char* keysHelp();

 private:
  void loadLocked();
  void lock();
  void unlock();

  Preferences prefs_;
  NodeConfig config_;
  SemaphoreHandle_t mutex_ = nullptr;
};
