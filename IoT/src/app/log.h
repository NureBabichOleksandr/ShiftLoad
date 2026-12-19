#pragma once

#include <Arduino.h>

void logBegin();

void logf(const char* tag, const char* fmt, ...) __attribute__((format(printf, 2, 3)));

class ConsoleLock {
 public:
  ConsoleLock();
  ~ConsoleLock();
  ConsoleLock(const ConsoleLock&) = delete;
  ConsoleLock& operator=(const ConsoleLock&) = delete;
};
