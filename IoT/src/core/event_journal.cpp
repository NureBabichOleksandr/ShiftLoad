#include "core/event_journal.h"

#include <string.h>

#include "app/log.h"
#include "core/time_utils.h"

EventJournal::EventJournal(RingFile<NodeEvent>& queue) : queue_(queue) {}

void EventJournal::begin() {
  if (mutex_ == nullptr) mutex_ = xSemaphoreCreateMutex();
}

void EventJournal::emit(EventKind kind, int8_t channel, uint8_t flag, float value1, float value2,
                        uint32_t aux, const char* note) {
  NodeEvent event{};
  event.epoch = nowEpoch();
  event.kind = kind;
  event.channel = channel;
  event.flag = flag;
  event.value1 = value1;
  event.value2 = value2;
  event.aux = aux;
  if (note != nullptr) strlcpy(event.note, note, sizeof(event.note));

  char text[128];
  describeEvent(event, text, sizeof(text));
  logf("EVENT", "%s", text);

  if (mutex_ != nullptr) xSemaphoreTake(mutex_, portMAX_DELAY);
  recent_[(recentHead_ + recentCount_) % kRecentSize] = event;
  if (recentCount_ < kRecentSize) {
    ++recentCount_;
  } else {
    recentHead_ = (recentHead_ + 1) % kRecentSize;
  }
  if (mutex_ != nullptr) xSemaphoreGive(mutex_);

  if (event.epoch == 0) {
    logf("EVENT", "clock not synced: event kept on the console only");
  } else if (!queue_.push(event)) {
    logf("ERROR", "event log write failed");
  }
}

uint8_t EventJournal::recent(NodeEvent* out, uint8_t max) {
  if (mutex_ != nullptr) xSemaphoreTake(mutex_, portMAX_DELAY);
  const uint8_t count = recentCount_ < max ? recentCount_ : max;
  const uint8_t skip = recentCount_ - count;
  for (uint8_t i = 0; i < count; ++i) out[i] = recent_[(recentHead_ + skip + i) % kRecentSize];
  if (mutex_ != nullptr) xSemaphoreGive(mutex_);
  return count;
}
