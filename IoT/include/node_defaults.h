#pragma once

#include <stdint.h>

#define FW_VERSION "0.4.0"

#if __has_include("local_config.h")
#include "local_config.h"
#endif

#ifndef DEFAULT_WIFI_SSID
#define DEFAULT_WIFI_SSID "Wokwi-GUEST"
#endif
#ifndef DEFAULT_WIFI_PASS
#define DEFAULT_WIFI_PASS ""
#endif
#ifndef DEFAULT_SERVER_URL
#define DEFAULT_SERVER_URL "http://host.wokwi.internal:8000/api/v1"
#endif
#ifndef DEFAULT_DEVICE_KEY
#define DEFAULT_DEVICE_KEY ""
#endif

#define DEFAULT_UPLOAD_INTERVAL_S 60
#define DEFAULT_SCHEDULE_POLL_S 60
// 230 V household grid: undervoltage at -10 % (207 V), 16 A input breaker
#define DEFAULT_UNDERVOLTAGE_V 207.0f
#define DEFAULT_CURRENT_LIMIT_MA 16000
#define DEFAULT_PV_PEAK_W 3000.0f
#define DEFAULT_STORAGE_CAPACITY_WH 5000.0f
#define DEFAULT_STORAGE_SOC_PCT 60.0f

#define PIN_SUPPLY_SENSE 35
#define PIN_LIGHT_SENSOR 34
#define PIN_FAULT_BUTTON 32
static constexpr uint8_t kChannelPins[] = {25, 26, 27, 14};
