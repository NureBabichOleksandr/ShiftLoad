#include "app/log.h"

#include <stdarg.h>
#include <time.h>

#include "core/time_utils.h"

static SemaphoreHandle_t gConsoleMutex = nullptr;

void logBegin() {
  if (gConsoleMutex == nullptr) gConsoleMutex = xSemaphoreCreateRecursiveMutex();
}

ConsoleLock::ConsoleLock() {
  if (gConsoleMutex != nullptr) xSemaphoreTakeRecursive(gConsoleMutex, portMAX_DELAY);
}

ConsoleLock::~ConsoleLock() {
  if (gConsoleMutex != nullptr) xSemaphoreGiveRecursive(gConsoleMutex);
}

void logf(const char* tag, const char* fmt, ...) {
  char message[256];
  va_list args;
  va_start(args, fmt);
  vsnprintf(message, sizeof(message), fmt, args);
  va_end(args);

  char stamp[16];
  const uint32_t epoch = nowEpoch();
  if (epoch != 0) {
    const time_t value = epoch;
    struct tm parts;
    gmtime_r(&value, &parts);
    strftime(stamp, sizeof(stamp), "%H:%M:%S", &parts);
  } else {
    snprintf(stamp, sizeof(stamp), "+%lus", static_cast<unsigned long>(millis() / 1000));
  }
  ConsoleLock lock;
  Serial.printf("[%s] [%s] %s\n", stamp, tag, message);
}
