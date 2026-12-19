#pragma once

#include <Arduino.h>

class WifiManager {
 public:
  void begin(const String& ssid, const String& pass);
  void reconnect(const String& ssid, const String& pass);
  bool maintain();
  bool justConnected();

 private:
  void connect();

  String ssid_;
  String pass_;
  uint32_t lastAttemptMs_ = 0;
  uint32_t backoffMs_ = 5000;
  bool connected_ = false;
  bool justConnected_ = false;
};
