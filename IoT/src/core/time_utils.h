#pragma once

#include <stddef.h>
#include <stdint.h>

constexpr uint32_t kMinValidEpoch = 1700000000UL;

// Current UTC time in seconds, or 0 while the clock is not synced
uint32_t nowEpoch();

bool parseIsoUtc(const char* text, uint32_t& epoch);

void formatIsoUtc(uint32_t epoch, char* out, size_t size);
