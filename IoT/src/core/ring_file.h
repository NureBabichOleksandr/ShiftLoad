#pragma once

#include <Arduino.h>
#include <LittleFS.h>

// Fixed-size record queue in a LittleFS file that survives reboots and power loss.
// When full, the oldest record is overwritten. Records are removed only by pop(), which the
// sync service calls after the server has accepted them, so nothing is lost while offline.
// Thread-safe: the control loop pushes, the network task peeks and pops.
template <typename T>
class RingFile {
 public:
  RingFile(const char* path, uint32_t capacity) : path_(path), capacity_(capacity) {}

  bool begin() {
    if (mutex_ == nullptr) mutex_ = xSemaphoreCreateMutex();
    Lock lock(mutex_);
    if (LittleFS.exists(path_)) {
      File file = LittleFS.open(path_, "r");
      const bool read = file && file.read(reinterpret_cast<uint8_t*>(&header_), sizeof(header_)) ==
                                    sizeof(header_);
      file.close();
      if (read && header_.magic == kMagic && header_.capacity == capacity_ &&
          header_.recordSize == sizeof(T) && header_.count <= capacity_) {
        ready_ = true;
        return true;
      }
      LittleFS.remove(path_);
    }
    header_ = Header{kMagic, capacity_, static_cast<uint32_t>(sizeof(T)), 0, 0};
    ready_ = writeHeader(true);
    return ready_;
  }

  bool push(const T& record) {
    Lock lock(mutex_);
    if (!ready_) return false;
    const uint32_t index = (header_.head + header_.count) % capacity_;
    File file = LittleFS.open(path_, "r+");
    if (!file) return false;
    const bool written = file.seek(offsetOf(index)) &&
                         file.write(reinterpret_cast<const uint8_t*>(&record), sizeof(T)) ==
                             sizeof(T);
    file.close();
    if (!written) return false;
    if (header_.count < capacity_) {
      ++header_.count;
    } else {
      header_.head = (header_.head + 1) % capacity_;
    }
    return writeHeader(false);
  }

  uint32_t peek(T* out, uint32_t max) {
    Lock lock(mutex_);
    if (!ready_) return 0;
    const uint32_t count = header_.count < max ? header_.count : max;
    if (count == 0) return 0;
    File file = LittleFS.open(path_, "r");
    if (!file) return 0;
    uint32_t done = 0;
    for (; done < count; ++done) {
      const uint32_t index = (header_.head + done) % capacity_;
      if (!file.seek(offsetOf(index)) ||
          file.read(reinterpret_cast<uint8_t*>(&out[done]), sizeof(T)) != sizeof(T)) {
        break;
      }
    }
    file.close();
    return done;
  }

  void pop(uint32_t count) {
    Lock lock(mutex_);
    if (!ready_) return;
    if (count > header_.count) count = header_.count;
    header_.head = (header_.head + count) % capacity_;
    header_.count -= count;
    writeHeader(false);
  }

  void clear() {
    Lock lock(mutex_);
    if (!ready_) return;
    header_.head = 0;
    header_.count = 0;
    writeHeader(false);
  }

  uint32_t size() {
    Lock lock(mutex_);
    return header_.count;
  }

  uint32_t capacity() const { return capacity_; }
  bool ready() const { return ready_; }

 private:
  static constexpr uint32_t kMagic = 0x534C4C47;

  struct Header {
    uint32_t magic;
    uint32_t capacity;
    uint32_t recordSize;
    uint32_t head;
    uint32_t count;
  };

  class Lock {
   public:
    explicit Lock(SemaphoreHandle_t mutex) : mutex_(mutex) {
      if (mutex_ != nullptr) xSemaphoreTake(mutex_, portMAX_DELAY);
    }
    ~Lock() {
      if (mutex_ != nullptr) xSemaphoreGive(mutex_);
    }

   private:
    SemaphoreHandle_t mutex_;
  };

  uint32_t offsetOf(uint32_t index) const {
    return sizeof(Header) + index * static_cast<uint32_t>(sizeof(T));
  }

  bool writeHeader(bool create) {
    File file = LittleFS.open(path_, create ? "w" : "r+");
    if (!file) return false;
    const bool written =
        file.seek(0) &&
        file.write(reinterpret_cast<const uint8_t*>(&header_), sizeof(header_)) == sizeof(header_);
    file.close();
    return written;
  }

  const char* path_;
  uint32_t capacity_;
  Header header_{};
  bool ready_ = false;
  SemaphoreHandle_t mutex_ = nullptr;
};
