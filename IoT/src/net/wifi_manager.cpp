#include "net/wifi_manager.h"

#include <WiFi.h>

#include "app/log.h"

namespace {
constexpr uint32_t kFirstBackoffMs = 5000;
constexpr uint32_t kMaxBackoffMs = 30000;
constexpr int kWokwiGuestChannel = 6;
}

void WifiManager::begin(const String& ssid, const String& pass) {
  WiFi.mode(WIFI_STA);
  reconnect(ssid, pass);
}

void WifiManager::reconnect(const String& ssid, const String& pass) {
  ssid_ = ssid;
  pass_ = pass;
  backoffMs_ = kFirstBackoffMs;
  WiFi.disconnect();
  connect();
}

void WifiManager::connect() {
  logf("WIFI", "connecting to '%s'", ssid_.c_str());
  if (ssid_ == "Wokwi-GUEST") {
    WiFi.begin(ssid_.c_str(), pass_.c_str(), kWokwiGuestChannel);
  } else {
    WiFi.begin(ssid_.c_str(), pass_.c_str());
  }
  lastAttemptMs_ = millis();
}

bool WifiManager::maintain() {
  const bool connected = WiFi.status() == WL_CONNECTED;
  if (connected && !connected_) {
    logf("WIFI", "connected, IP %s, RSSI %d dBm", WiFi.localIP().toString().c_str(), WiFi.RSSI());
    backoffMs_ = kFirstBackoffMs;
    justConnected_ = true;
  } else if (!connected && connected_) {
    logf("WIFI", "link lost; working offline from the local schedule");
  }
  connected_ = connected;

  if (!connected && millis() - lastAttemptMs_ >= backoffMs_) {
    WiFi.disconnect();
    connect();
    backoffMs_ = backoffMs_ * 2 > kMaxBackoffMs ? kMaxBackoffMs : backoffMs_ * 2;
  }
  return connected;
}

bool WifiManager::justConnected() {
  const bool value = justConnected_;
  justConnected_ = false;
  return value;
}
