#include "config/config_store.h"

#include "node_defaults.h"

namespace {
constexpr const char* kNamespace = "shiftload";
constexpr const char* kScheduleNamespace = "schedule";
constexpr const char* kScheduleKey = "active";
constexpr uint32_t kScheduleVersion = 1;

bool parseFloatIn(const String& text, float min, float max, float& out) {
  char* end = nullptr;
  const float value = strtof(text.c_str(), &end);
  if (end == text.c_str() || *end != '\0' || value < min || value > max) return false;
  out = value;
  return true;
}

bool parseUintIn(const String& text, uint32_t min, uint32_t max, uint32_t& out) {
  char* end = nullptr;
  const unsigned long value = strtoul(text.c_str(), &end, 10);
  if (end == text.c_str() || *end != '\0' || value < min || value > max) return false;
  out = value;
  return true;
}
}

const char* powerModeName(PowerMode mode) { return mode == PowerMode::Eco ? "eco" : "normal"; }

void ConfigStore::lock() { xSemaphoreTake(mutex_, portMAX_DELAY); }
void ConfigStore::unlock() { xSemaphoreGive(mutex_); }

bool ConfigStore::begin() {
  if (mutex_ == nullptr) mutex_ = xSemaphoreCreateMutex();
  lock();
  const bool ok = prefs_.begin(kNamespace, false);
  loadLocked();
  unlock();
  return ok;
}

void ConfigStore::loadLocked() {
  config_.wifiSsid = prefs_.getString("ssid", DEFAULT_WIFI_SSID);
  config_.wifiPass = prefs_.getString("pass", DEFAULT_WIFI_PASS);
  config_.serverUrl = prefs_.getString("server", DEFAULT_SERVER_URL);
  config_.deviceKey = prefs_.getString("key", DEFAULT_DEVICE_KEY);
  config_.uploadIntervalS = prefs_.getUShort("upload", DEFAULT_UPLOAD_INTERVAL_S);
  config_.schedulePollS = prefs_.getUShort("poll", DEFAULT_SCHEDULE_POLL_S);
  config_.undervoltageV = prefs_.getFloat("uv", DEFAULT_UNDERVOLTAGE_V);
  config_.currentLimitMa = prefs_.getUInt("limit", DEFAULT_CURRENT_LIMIT_MA);
  config_.pvPeakW = prefs_.getFloat("pv", DEFAULT_PV_PEAK_W);
  config_.storageCapacityWh = prefs_.getFloat("storage", DEFAULT_STORAGE_CAPACITY_WH);
  config_.powerMode = static_cast<PowerMode>(prefs_.getUChar("power", 0));
}

NodeConfig ConfigStore::snapshot() {
  lock();
  NodeConfig copy = config_;
  unlock();
  return copy;
}

bool ConfigStore::set(const String& key, const String& rawValue, String& error) {
  String value = rawValue;
  value.trim();
  float number = 0;
  uint32_t integer = 0;
  lock();
  bool ok = true;
  if (key == "ssid") {
    ok = value.length() > 0 && value.length() <= 32;
    if (ok) {
      prefs_.putString("ssid", value);
    } else {
      error = "SSID must be 1..32 characters";
    }
  } else if (key == "pass") {
    ok = value.length() <= 63;
    if (ok) {
      prefs_.putString("pass", value);
    } else {
      error = "password must be up to 63 characters";
    }
  } else if (key == "server") {
    while (value.endsWith("/")) value.remove(value.length() - 1);
    ok = value.startsWith("http://") || value.startsWith("https://");
    if (ok) {
      prefs_.putString("server", value);
    } else {
      error = "URL must start with http:// or https://";
    }
  } else if (key == "key") {
    ok = value.length() >= 16 && value.length() <= 128;
    if (ok) {
      prefs_.putString("key", value);
    } else {
      error = "device key must be 16..128 characters";
    }
  } else if (key == "upload") {
    ok = parseUintIn(value, 10, 3600, integer);
    if (ok) {
      prefs_.putUShort("upload", integer);
    } else {
      error = "upload interval must be 10..3600 s";
    }
  } else if (key == "poll") {
    ok = parseUintIn(value, 10, 3600, integer);
    if (ok) {
      prefs_.putUShort("poll", integer);
    } else {
      error = "schedule poll interval must be 10..3600 s";
    }
  } else if (key == "uv") {
    ok = parseFloatIn(value, 100.0f, 240.0f, number);
    if (ok) {
      prefs_.putFloat("uv", number);
    } else {
      error = "undervoltage limit must be 100..240 V";
    }
  } else if (key == "limit") {
    ok = parseUintIn(value, 100, 100000, integer);
    if (ok) {
      prefs_.putUInt("limit", integer);
    } else {
      error = "current limit must be 100..100000 mA";
    }
  } else if (key == "pv") {
    ok = parseFloatIn(value, 0.0f, 100000.0f, number);
    if (ok) {
      prefs_.putFloat("pv", number);
    } else {
      error = "PV peak must be 0..100000 W";
    }
  } else if (key == "storage") {
    ok = parseFloatIn(value, 1.0f, 100000.0f, number);
    if (ok) {
      prefs_.putFloat("storage", number);
    } else {
      error = "storage capacity must be 1..100000 Wh";
    }
  } else {
    ok = false;
    error = "unknown setting";
  }
  if (ok) loadLocked();
  unlock();
  return ok;
}

void ConfigStore::setCurrentLimitMa(uint32_t limitMa) {
  lock();
  if (config_.currentLimitMa != limitMa) {
    prefs_.putUInt("limit", limitMa);
    config_.currentLimitMa = limitMa;
  }
  unlock();
}

void ConfigStore::setPowerMode(PowerMode mode) {
  lock();
  prefs_.putUChar("power", static_cast<uint8_t>(mode));
  config_.powerMode = mode;
  unlock();
}

void ConfigStore::factoryReset() {
  lock();
  prefs_.clear();
  loadLocked();
  unlock();
  clearSchedule();
}

bool ConfigStore::saveSchedule(const Schedule& schedule) {
  Preferences store;
  if (!store.begin(kScheduleNamespace, false)) return false;
  store.putUInt("version", kScheduleVersion);
  const bool ok = store.putBytes(kScheduleKey, &schedule, sizeof(Schedule)) == sizeof(Schedule);
  store.end();
  return ok;
}

bool ConfigStore::loadSchedule(Schedule& schedule) {
  Preferences store;
  if (!store.begin(kScheduleNamespace, true)) return false;
  const bool ok = store.getUInt("version", 0) == kScheduleVersion &&
                  store.getBytesLength(kScheduleKey) == sizeof(Schedule) &&
                  store.getBytes(kScheduleKey, &schedule, sizeof(Schedule)) == sizeof(Schedule);
  store.end();
  return ok;
}

void ConfigStore::clearSchedule() {
  Preferences store;
  if (!store.begin(kScheduleNamespace, false)) return;
  store.clear();
  store.end();
}

const char* ConfigStore::keysHelp() {
  return "  ssid <name>       Wi-Fi network\n"
         "  pass <password>   Wi-Fi password\n"
         "  server <url>      API base URL, e.g. http://host.wokwi.internal:8000/api/v1\n"
         "  key <api_key>     device key from POST /nodes\n"
         "  upload <s>        telemetry upload interval, 10..3600\n"
         "  poll <s>          schedule poll interval, 10..3600\n"
         "  uv <V>            undervoltage limit, 100..240\n"
         "  limit <mA>        current limit until the server sends its value\n"
         "  pv <W>            simulated generation at 100000 lux\n"
         "  storage <Wh>      simulated storage capacity\n";
}
