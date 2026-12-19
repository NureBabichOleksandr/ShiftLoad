#include "config/config_cli.h"

#include "app/log.h"
#include "core/time_utils.h"
#include "node_defaults.h"

namespace {
constexpr size_t kMaxLine = 200;

String maskSecret(const String& secret) {
  if (secret.isEmpty()) return "(not set)";
  if (secret.length() <= 8) return "****";
  return secret.substring(0, 4) + "..." + secret.substring(secret.length() - 4);
}

String isoOrDash(uint32_t epoch) {
  if (epoch == 0) return "-";
  char iso[24];
  formatIsoUtc(epoch, iso, sizeof(iso));
  return String(iso);
}

void splitWords(const String& line, String& first, String& second, String& rest) {
  const int a = line.indexOf(' ');
  first = a < 0 ? line : line.substring(0, a);
  if (a < 0) return;
  String tail = line.substring(a + 1);
  tail.trim();
  const int b = tail.indexOf(' ');
  second = b < 0 ? tail : tail.substring(0, b);
  if (b >= 0) {
    rest = tail.substring(b + 1);
    rest.trim();
  }
}
}

ConfigCli::ConfigCli(NodeContext& context) : ctx_(context) {}

void ConfigCli::begin() {
  buffer_.reserve(kMaxLine);
  logf("CLI", "type 'help' for commands");
}

void ConfigCli::poll() {
  while (Serial.available() > 0) {
    const char c = static_cast<char>(Serial.read());
    if (c == '\r' || c == '\n') {
      if (!buffer_.isEmpty()) {
        Serial.println();
        execute(buffer_);
        buffer_ = "";
      }
    } else if (c == 8 || c == 127) {
      if (!buffer_.isEmpty()) {
        buffer_.remove(buffer_.length() - 1);
        Serial.print("\b \b");
      }
    } else if (buffer_.length() < kMaxLine && isPrintable(c)) {
      buffer_ += c;
      Serial.print(c);
    }
  }
}

void ConfigCli::execute(String line) {
  line.trim();
  String command, arg, rest;
  splitWords(line, command, arg, rest);
  command.toLowerCase();

  if (command == "help") {
    printHelp();
  } else if (command == "config" || command == "show") {
    printConfig();
  } else if (command == "status") {
    printStatus();
  } else if (command == "channels") {
    printChannels();
  } else if (command == "log") {
    printLog();
  } else if (command == "set") {
    handleSet(arg, rest);
  } else if (command == "wifi") {
    String error;
    if (arg.isEmpty()) {
      logf("CLI", "usage: wifi <ssid> [password]");
    } else if (!ctx_.config.set("ssid", arg, error) || !ctx_.config.set("pass", rest, error)) {
      logf("CLI", "error: %s", error.c_str());
    } else {
      ctx_.journal.emit(EventKind::ConfigChanged, -1, 0, 0, 0, 0, "wifi");
      ctx_.shared.requestReconnect();
    }
  } else if (command == "power") {
    arg.toLowerCase();
    if (arg != "normal" && arg != "eco") {
      logf("CLI", "usage: power <normal|eco>");
    } else {
      const PowerMode mode = arg == "eco" ? PowerMode::Eco : PowerMode::Normal;
      ctx_.config.setPowerMode(mode);
      ctx_.power.apply(mode);
      const NodeConfig cfg = ctx_.config.snapshot();
      logf("POWER", "telemetry upload every %u s",
           PowerManager::uploadIntervalS(mode, cfg.uploadIntervalS));
      ctx_.journal.emit(EventKind::ConfigChanged, -1, 0, 0, 0, 0, "power");
    }
  } else if (command == "sync") {
    ctx_.shared.requestSync();
    logf("CLI", "upload requested");
  } else if (command == "monitor") {
    ctx_.monitorEnabled = arg != "off";
    logf("CLI", "measurement monitor %s", ctx_.monitorEnabled ? "on" : "off");
  } else if (command == "sim") {
    handleSim(arg, rest);
  } else if (command == "fw" || command == "version") {
    logf("CLI", "firmware %s, built %s %s; remote update is not part of this release",
         FW_VERSION, __DATE__, __TIME__);
  } else if (command == "reboot") {
    restart("reboot requested");
  } else if (command == "factory-reset") {
    ctx_.config.factoryReset();
    ctx_.telemetry.clear();
    ctx_.journal.queue().clear();
    restart("factory reset: settings, cached schedule and local log erased");
  } else {
    logf("CLI", "unknown command '%s'; type 'help'", command.c_str());
  }
}

void ConfigCli::printHelp() {
  ConsoleLock lock;
  Serial.print(
      "Commands:\n"
      "  status                 network, schedule, limits and channel overview\n"
      "  channels               live readings of every channel meter\n"
      "  config                 current settings\n"
      "  set <setting> <value>  change a setting (stored in flash):\n");
  Serial.print(ConfigStore::keysHelp());
  Serial.print(
      "  wifi <ssid> [password] change the Wi-Fi network and reconnect\n"
      "  power <normal|eco>     energy mode\n"
      "  sync                   upload the local log now\n"
      "  log                    latest events\n"
      "  monitor <on|off>       periodic measurement line\n"
      "  sim fault <ch|off>     simulate an overloaded load on a channel\n"
      "  sim stuck <ch|off>     simulate a switch that does not close\n"
      "  sim soc <pct>          set the simulated storage charge\n"
      "  fw                     firmware version\n"
      "  reboot                 restart the node\n"
      "  factory-reset          erase settings, cached schedule and local log, then restart\n");
}

void ConfigCli::printConfig() {
  const NodeConfig cfg = ctx_.config.snapshot();
  ConsoleLock lock;
  Serial.printf("ssid     %s\n", cfg.wifiSsid.c_str());
  Serial.printf("pass     %s\n", cfg.wifiPass.isEmpty() ? "(empty)" : "****");
  Serial.printf("server   %s\n", cfg.serverUrl.c_str());
  Serial.printf("key      %s\n", maskSecret(cfg.deviceKey).c_str());
  Serial.printf("upload   %u s (effective %u s)\n", cfg.uploadIntervalS,
                PowerManager::uploadIntervalS(cfg.powerMode, cfg.uploadIntervalS));
  Serial.printf("poll     %u s\n", cfg.schedulePollS);
  Serial.printf("uv       %.2f V\n", cfg.undervoltageV);
  Serial.printf("limit    %lu mA\n", static_cast<unsigned long>(cfg.currentLimitMa));
  Serial.printf("pv       %.1f W\n", cfg.pvPeakW);
  Serial.printf("storage  %.1f Wh\n", cfg.storageCapacityWh);
  Serial.printf("power    %s\n", powerModeName(cfg.powerMode));
}

void ConfigCli::printStatus() {
  const NodeConfig cfg = ctx_.config.snapshot();
  const NetStatus net = ctx_.shared.status();
  const Schedule& schedule = ctx_.executor.schedule();
  ConsoleLock lock;
  Serial.printf("ShiftLoad node fw %s, uptime %lu s, CPU %lu MHz, power mode %s\n", FW_VERSION,
                static_cast<unsigned long>(millis() / 1000),
                static_cast<unsigned long>(getCpuFrequencyMhz()), powerModeName(cfg.powerMode));
  Serial.printf("Wi-Fi    %s (%s, IP %s, RSSI %d dBm)\n",
                net.wifiConnected ? "connected" : "offline", cfg.wifiSsid.c_str(), net.ip,
                net.rssi);
  Serial.printf("Clock    %s\n", isoOrDash(nowEpoch()).c_str());
  Serial.printf("Server   %s, key %s, last HTTP %d, %s\n", cfg.serverUrl.c_str(),
                maskSecret(cfg.deviceKey).c_str(), net.lastHttpCode,
                net.serverOk ? "reachable" : "not reachable");
  Serial.printf("Node     serial %s, current limit %lu mA, undervoltage %.2f V\n",
                net.serial[0] ? net.serial : "?", static_cast<unsigned long>(cfg.currentLimitMa),
                cfg.undervoltageV);
  Serial.printf("Sync     last upload %s, last schedule poll %s\n",
                isoOrDash(net.lastUploadEpoch).c_str(), isoOrDash(net.lastScheduleEpoch).c_str());
  Serial.printf("Log      telemetry %lu/%lu, events %lu/%lu waiting for upload\n",
                static_cast<unsigned long>(ctx_.telemetry.size()),
                static_cast<unsigned long>(ctx_.telemetry.capacity()),
                static_cast<unsigned long>(ctx_.journal.queue().size()),
                static_cast<unsigned long>(ctx_.journal.queue().capacity()));
  if (ctx_.executor.loaded()) {
    Serial.printf("Schedule plan %s, %u slots, expires %s%s\n",
                  schedule.planId[0] ? schedule.planId : "none", schedule.slotTotal(),
                  isoOrDash(schedule.expiresAt).c_str(),
                  schedule.expired(nowEpoch()) ? " (expired: safe states)" : "");
  } else {
    Serial.println("Schedule none yet: all loads in their safe state");
  }
  Serial.printf("Checks   switching verified %lu, failed %lu; node limit: %s\n",
                static_cast<unsigned long>(ctx_.verifier.verified()),
                static_cast<unsigned long>(ctx_.verifier.failed()),
                limitReasonName(ctx_.guard.nodeReason()));
  printChannels();
}

void ConfigCli::printChannels() {
  const Sample& sample = ctx_.lastSample;
  const Schedule& schedule = ctx_.executor.schedule();
  ConsoleLock lock;
  Serial.printf("Line     %.1f V, %.2f A (supply %.1f V); light %.0f lux; storage %.1f %%\n",
                sample.busVoltageV, sample.busCurrentA, ctx_.powerBus.supplyVoltage(),
                sample.illuminanceLux, sample.storageSocPct);
  Serial.println("CH  load     safe  state  V       I        limit");
  for (uint8_t channel = 0; channel < kChannelCount; ++channel) {
    const ChannelPlan& plan = schedule.channels[channel];
    const ChannelReading& reading = sample.channels[channel];
    char load[12];
    if (ctx_.executor.loaded() && plan.configured) {
      snprintf(load, sizeof(load), "%.1f W", plan.declaredPowerW);
    } else {
      snprintf(load, sizeof(load), "-");
    }
    const LimitReason reason = ctx_.guard.channelReason(channel);
    Serial.printf("%-3u %-8s %-5s %-6s %-7.2f %-8.3f %s%s%s\n", channel, load,
                  plan.configured ? (plan.safeOn ? "on" : "off") : "-", reading.isOn ? "ON" : "off",
                  reading.voltageV, reading.currentA,
                  reason != LimitReason::None ? limitReasonName(reason) : "-",
                  ctx_.powerBus.faultChannel() == channel ? " [sim fault]" : "",
                  ctx_.powerBus.stuckChannel() == channel ? " [sim stuck]" : "");
  }
}

void ConfigCli::printLog() {
  NodeEvent events[16];
  const uint8_t count = ctx_.journal.recent(events, 16);
  ConsoleLock lock;
  if (count == 0) Serial.println("no events yet");
  char text[128];
  for (uint8_t i = 0; i < count; ++i) {
    describeEvent(events[i], text, sizeof(text));
    Serial.printf("%s  %s\n", isoOrDash(events[i].epoch).c_str(), text);
  }
}

void ConfigCli::handleSet(const String& rawKey, const String& value) {
  String key = rawKey;
  key.toLowerCase();
  if (key.isEmpty()) {
    logf("CLI", "usage: set <setting> <value>; see 'help'");
    return;
  }
  String error;
  if (!ctx_.config.set(key, value, error)) {
    logf("CLI", "error: %s", error.c_str());
    return;
  }
  logf("CLI", "%s saved", key.c_str());
  ctx_.journal.emit(EventKind::ConfigChanged, -1, 0, 0, 0, 0, key.c_str());

  const NodeConfig cfg = ctx_.config.snapshot();
  if (key == "ssid" || key == "pass") {
    ctx_.shared.requestReconnect();
  } else if (key == "uv" || key == "limit") {
    ctx_.guard.setSettings(LimitSettings{cfg.undervoltageV, cfg.currentLimitMa});
  } else if (key == "storage") {
    ctx_.storage.configure(cfg.storageCapacityWh, ctx_.storage.read().socPct);
  }
}

void ConfigCli::handleSim(const String& rawWhat, const String& arg) {
  String what = rawWhat;
  what.toLowerCase();
  const bool off = arg.equalsIgnoreCase("off") || arg.isEmpty();
  const int channel = off ? -1 : arg.toInt();
  if ((what == "fault" || what == "stuck") && !off && (channel < 0 || channel >= kChannelCount)) {
    logf("CLI", "channel must be 0..%u or off", kChannelCount - 1);
    return;
  }
  if (what == "fault") {
    ctx_.powerBus.setFaultChannel(channel);
    if (channel < 0) {
      logf("SIM", "overload cleared");
    } else {
      logf("SIM", "overload injected on ch=%d", channel);
    }
  } else if (what == "stuck") {
    ctx_.powerBus.setStuckChannel(channel);
    if (channel < 0) {
      logf("SIM", "stuck switch cleared");
    } else {
      logf("SIM", "switch of ch=%d will not close", channel);
    }
  } else if (what == "soc") {
    const float soc = arg.toFloat();
    ctx_.storage.configure(ctx_.config.snapshot().storageCapacityWh, soc);
    logf("SIM", "storage charge set to %.1f %%", ctx_.storage.read().socPct);
  } else {
    logf("CLI", "usage: sim fault <ch|off> | sim stuck <ch|off> | sim soc <pct>");
  }
}

void ConfigCli::restart(const char* reason) {
  logf("CLI", "%s; restarting", reason);
  Serial.flush();
  delay(200);
  ESP.restart();
}
