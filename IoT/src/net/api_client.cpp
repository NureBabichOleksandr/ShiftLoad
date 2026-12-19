#include "net/api_client.h"

#include <HTTPClient.h>
#include <WiFiClient.h>
#include <WiFiClientSecure.h>

namespace {
constexpr uint16_t kTimeoutMs = 5000;
}

void ApiClient::configure(const String& baseUrl, const String& deviceKey) {
  baseUrl_ = baseUrl;
  deviceKey_ = deviceKey;
}

HttpResponse ApiClient::get(const char* path) { return request(path, nullptr); }

HttpResponse ApiClient::post(const char* path, const String& body) { return request(path, &body); }

HttpResponse ApiClient::request(const char* path, const String* body) {
  const String url = baseUrl_ + path;
  HTTPClient http;
  WiFiClient plain;
  WiFiClientSecure tls;
  bool started;
  if (url.startsWith("https://")) {
    // The lab stand talks plain HTTP to the local backend through the Wokwi gateway.
    // For a deployed server the CA certificate must be pinned with tls.setCACert().
    tls.setInsecure();
    started = http.begin(tls, url);
  } else {
    started = http.begin(plain, url);
  }
  if (!started) return HttpResponse{-1, "bad URL"};

  http.setConnectTimeout(kTimeoutMs);
  http.setTimeout(kTimeoutMs);
  http.addHeader("X-Device-Key", deviceKey_);
  http.addHeader("Accept", "application/json");
  int code;
  if (body != nullptr) {
    http.addHeader("Content-Type", "application/json");
    code = http.POST(*body);
  } else {
    code = http.GET();
  }
  HttpResponse response{code, code > 0 ? http.getString() : HTTPClient::errorToString(code)};
  http.end();
  return response;
}
