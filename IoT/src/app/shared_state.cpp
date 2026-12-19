#include "app/shared_state.h"

void SharedState::begin() {
  if (mutex_ == nullptr) mutex_ = xSemaphoreCreateMutex();
}

void SharedState::lock() { xSemaphoreTake(mutex_, portMAX_DELAY); }
void SharedState::unlock() { xSemaphoreGive(mutex_); }

void SharedState::postSchedule(const Schedule& schedule) {
  lock();
  pending_ = schedule;
  hasPending_ = true;
  unlock();
}

bool SharedState::takeSchedule(Schedule& out) {
  lock();
  const bool had = hasPending_;
  if (had) {
    out = pending_;
    hasPending_ = false;
  }
  unlock();
  return had;
}

NetStatus SharedState::status() {
  lock();
  NetStatus copy = status_;
  unlock();
  return copy;
}

void SharedState::setStatus(const NetStatus& status) {
  lock();
  status_ = status;
  unlock();
}

void SharedState::requestSync() {
  lock();
  syncRequested_ = true;
  unlock();
}

bool SharedState::consumeSyncRequest() {
  lock();
  const bool requested = syncRequested_;
  syncRequested_ = false;
  unlock();
  return requested;
}

void SharedState::requestReconnect() {
  lock();
  reconnectRequested_ = true;
  unlock();
}

bool SharedState::consumeReconnectRequest() {
  lock();
  const bool requested = reconnectRequested_;
  reconnectRequested_ = false;
  unlock();
  return requested;
}
