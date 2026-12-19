#pragma once

#include <Arduino.h>

#include "app/node_context.h"

class ConfigCli {
 public:
  explicit ConfigCli(NodeContext& context);
  void begin();
  void poll();

 private:
  void execute(String line);
  void printHelp();
  void printConfig();
  void printStatus();
  void printChannels();
  void printLog();
  void handleSet(const String& key, const String& value);
  void handleSim(const String& what, const String& arg);
  void restart(const char* reason);

  NodeContext& ctx_;
  String buffer_;
};
