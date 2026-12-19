#pragma once

#include <Arduino.h>

struct HttpResponse {
  int code;
  String body;
};

class ApiClient {
 public:
  void configure(const String& baseUrl, const String& deviceKey);
  const String& baseUrl() const { return baseUrl_; }
  const String& deviceKey() const { return deviceKey_; }

  HttpResponse get(const char* path);
  HttpResponse post(const char* path, const String& body);

 private:
  HttpResponse request(const char* path, const String* body);

  String baseUrl_;
  String deviceKey_;
};
