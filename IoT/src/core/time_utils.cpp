#include "core/time_utils.h"

#include <stdio.h>
#include <time.h>

uint32_t nowEpoch() {
  const time_t now = time(nullptr);
  return now >= static_cast<time_t>(kMinValidEpoch) ? static_cast<uint32_t>(now) : 0;
}

static int64_t daysFromCivil(int64_t year, int64_t month, int64_t day) {
  year -= month <= 2 ? 1 : 0;
  const int64_t era = (year >= 0 ? year : year - 399) / 400;
  const int64_t yearOfEra = year - era * 400;
  const int64_t monthFromMarch = (month + 9) % 12;
  const int64_t dayOfYear = (153 * monthFromMarch + 2) / 5 + day - 1;
  const int64_t dayOfEra = yearOfEra * 365 + yearOfEra / 4 - yearOfEra / 100 + dayOfYear;
  return era * 146097 + dayOfEra - 719468;
}

bool parseIsoUtc(const char* text, uint32_t& epoch) {
  if (text == nullptr) return false;
  int year, month, day, hour, minute, second, consumed = 0;
  if (sscanf(text, "%4d-%2d-%2dT%2d:%2d:%2d%n", &year, &month, &day, &hour, &minute, &second,
             &consumed) != 6) {
    return false;
  }
  if (month < 1 || month > 12 || day < 1 || day > 31 || hour > 23 || minute > 59 || second > 60) {
    return false;
  }
  const char* rest = text + consumed;
  if (*rest == '.') {
    ++rest;
    while (*rest >= '0' && *rest <= '9') ++rest;
  }
  int64_t offsetSeconds = 0;
  if (*rest == '+' || *rest == '-') {
    int offsetHours = 0, offsetMinutes = 0;
    if (sscanf(rest + 1, "%2d:%2d", &offsetHours, &offsetMinutes) < 1) return false;
    offsetSeconds = (offsetHours * 3600 + offsetMinutes * 60) * (*rest == '-' ? -1 : 1);
  } else if (*rest != 'Z' && *rest != '\0') {
    return false;
  }
  const int64_t value = daysFromCivil(year, month, day) * 86400 + hour * 3600 + minute * 60 +
                        second - offsetSeconds;
  if (value < 0 || value > static_cast<int64_t>(UINT32_MAX)) return false;
  epoch = static_cast<uint32_t>(value);
  return true;
}

void formatIsoUtc(uint32_t epoch, char* out, size_t size) {
  const time_t value = static_cast<time_t>(epoch);
  struct tm parts;
  gmtime_r(&value, &parts);
  strftime(out, size, "%Y-%m-%dT%H:%M:%SZ", &parts);
}
