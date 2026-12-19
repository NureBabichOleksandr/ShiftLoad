#pragma once

#include <Arduino.h>

#include "core/ring_file.h"
#include "core/types.h"

// Local event log of the node: prints every event, keeps the latest ones for the CLI and
// queues them for upload. Events raised before the clock is synced cannot be timestamped,
// so they are only printed. Thread-safe.
class EventJournal {
 public:
  explicit EventJournal(RingFile<NodeEvent>& queue);
  void begin();

  void emit(EventKind kind, int8_t channel = -1, uint8_t flag = 0, float value1 = 0.0f,
            float value2 = 0.0f, uint32_t aux = 0, const char* note = nullptr);

  uint8_t recent(NodeEvent* out, uint8_t max);

  RingFile<NodeEvent>& queue() { return queue_; }

 private:
  static constexpr uint8_t kRecentSize = 16;

  RingFile<NodeEvent>& queue_;
  NodeEvent recent_[kRecentSize] = {};
  uint8_t recentHead_ = 0;
  uint8_t recentCount_ = 0;
  SemaphoreHandle_t mutex_ = nullptr;
};
