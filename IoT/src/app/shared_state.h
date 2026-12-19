#pragma once

#include <Arduino.h>

#include "core/schedule.h"

struct NetStatus {
  bool wifiConnected;
  bool clockSynced;
  bool serverOk;
  int lastHttpCode;
  uint32_t lastUploadEpoch;
  uint32_t lastScheduleEpoch;
  int rssi;
  char ip[16];
  char serial[33];
};

// Mailbox between the control loop (core 1) and the network task (core 0).
// The network task never touches the switches: it only hands over a validated schedule.
class SharedState {
 public:
  void begin();

  void postSchedule(const Schedule& schedule);
  bool takeSchedule(Schedule& out);

  NetStatus status();
  void setStatus(const NetStatus& status);

  void requestSync();
  bool consumeSyncRequest();
  void requestReconnect();
  bool consumeReconnectRequest();

 private:
  void lock();
  void unlock();

  SemaphoreHandle_t mutex_ = nullptr;
  Schedule pending_{};
  bool hasPending_ = false;
  NetStatus status_{};
  bool syncRequested_ = false;
  bool reconnectRequested_ = false;
};
