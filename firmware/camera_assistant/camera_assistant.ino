#include <Arduino.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <ESP_I2S.h>
#include <esp_camera.h>
#include <Adafruit_DRV2605.h>
#include "secrets.h"

// XIAO ESP32-S3 Sense. D6/GPIO43 is used for the external indicator,
// so hardware UART TX on D6 is unavailable in this build.
constexpr int PIN_BUTTON = 4;       // D3
constexpr int PIN_LED = 43;         // D6; external LED + current-limiting resistor
constexpr int PIN_SDA = 5;          // D4
constexpr int PIN_SCL = 6;          // D5
constexpr int PIN_I2S_BCLK = 1;     // D0
constexpr int PIN_I2S_WS = 2;       // D1
constexpr int PIN_I2S_DOUT = 3;     // D2
constexpr unsigned long TAP_WINDOW_MS = 400;

Adafruit_DRV2605 haptic;
I2SClass audioOut;
bool hapticReady = false;
bool cameraReady = false;

enum TapEvent { TAP_NONE, TAP_SINGLE, TAP_DOUBLE, TAP_TRIPLE };
enum PlaybackAction { PLAY_DONE, PLAY_STOP, PLAY_RESTART, PLAY_FAILED };

TapEvent pollButton() {
  static bool rawWasPressed = false;
  static bool stablePressed = false;
  static unsigned long rawChangedAt = 0;
  static unsigned long lastPressAt = 0;
  static uint8_t taps = 0;
  bool rawPressed = digitalRead(PIN_BUTTON) == LOW;
  unsigned long now = millis();
  if (rawPressed != rawWasPressed) {
    rawWasPressed = rawPressed;
    rawChangedAt = now;
  }
  if (now - rawChangedAt >= 25 && rawPressed != stablePressed) {
    stablePressed = rawPressed;
    if (stablePressed) {
      ++taps;
      lastPressAt = now;
      if (taps >= 3) {
        taps = 0;
        return TAP_TRIPLE;
      }
    }
  }
  if (taps && now - lastPressAt > TAP_WINDOW_MS) {
    TapEvent event = taps == 1 ? TAP_SINGLE : TAP_DOUBLE;
    taps = 0;
    return event;
  }
  return TAP_NONE;
}

void blink(uint8_t count) {
  for (uint8_t i = 0; i < count; ++i) {
    digitalWrite(PIN_LED, HIGH);
    delay(120);
    digitalWrite(PIN_LED, LOW);
    delay(120);
  }
}

void failVisible() {
  blink(4);
}

bool ensureWifi() {
  if (WiFi.status() == WL_CONNECTED) return true;
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long started = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - started < 15000) {
    delay(100);
  }
  return WiFi.status() == WL_CONNECTED;
}

void addAuthHeaders(HTTPClient &http) {
  http.addHeader("Authorization", String("Bearer ") + DEVICE_TOKEN);
  http.addHeader("X-Session-ID", SESSION_ID);
}

bool startCamera() {
  camera_config_t config = {};
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer = LEDC_TIMER_0;
  config.pin_d0 = 15;
  config.pin_d1 = 17;
  config.pin_d2 = 18;
  config.pin_d3 = 16;
  config.pin_d4 = 14;
  config.pin_d5 = 12;
  config.pin_d6 = 11;
  config.pin_d7 = 48;
  config.pin_xclk = 10;
  config.pin_pclk = 13;
  config.pin_vsync = 38;
  config.pin_href = 47;
  config.pin_sccb_sda = 40;
  config.pin_sccb_scl = 39;
  config.pin_pwdn = -1;
  config.pin_reset = -1;
  config.xclk_freq_hz = 20000000;
  config.pixel_format = PIXFORMAT_JPEG;
  config.frame_size = FRAMESIZE_VGA;
  config.jpeg_quality = 12;
  config.fb_count = 1;
  config.fb_location = CAMERA_FB_IN_PSRAM;
  config.grab_mode = CAMERA_GRAB_WHEN_EMPTY;
  return psramFound() && esp_camera_init(&config) == ESP_OK;
}

uint32_t le32(const uint8_t *p) {
  return uint32_t(p[0]) | uint32_t(p[1]) << 8 |
         uint32_t(p[2]) << 16 | uint32_t(p[3]) << 24;
}
uint16_t le16(const uint8_t *p) {
  return uint16_t(p[0]) | uint16_t(p[1]) << 8;
}

bool readExact(Stream &stream, uint8_t *data, size_t length) {
  size_t done = 0;
  while (done < length) {
    size_t n = stream.readBytes(data + done, length - done);
    if (!n) return false;
    done += n;
  }
  return true;
}

PlaybackAction playAudioOnce(const String &path) {
  if (!ensureWifi()) return PLAY_FAILED;
  WiFiClientSecure tls;
  tls.setCACert(ROOT_CA);
  HTTPClient http;
  if (!http.begin(tls, String(SERVER_BASE_URL) + path)) return PLAY_FAILED;
  addAuthHeaders(http);
  int status = http.GET();
  if (status != 200) {
    http.end();
    return PLAY_FAILED;
  }
  Stream *stream = http.getStreamPtr();
  stream->setTimeout(300);
  uint8_t header[12];
  if (!readExact(*stream, header, 12) || memcmp(header, "RIFF", 4) ||
      memcmp(header + 8, "WAVE", 4)) {
    http.end();
    return PLAY_FAILED;
  }
  bool formatFound = false;
  uint16_t channels = 0, bits = 0;
  uint32_t sampleRate = 0, dataLength = 0;
  while (!dataLength) {
    uint8_t chunk[8];
    if (!readExact(*stream, chunk, 8)) break;
    uint32_t length = le32(chunk + 4);
    bool padded = length & 1;
    if (!memcmp(chunk, "fmt ", 4) && length >= 16 && length <= 128) {
      uint8_t fmt[128];
      if (!readExact(*stream, fmt, length)) break;
      formatFound = le16(fmt) == 1;  // PCM
      channels = le16(fmt + 2);
      sampleRate = le32(fmt + 4);
      bits = le16(fmt + 14);
    } else if (!memcmp(chunk, "data", 4)) {
      dataLength = length;
      break;
    } else {
      uint8_t discard[64];
      while (length) {
        size_t n = min(uint32_t(sizeof(discard)), length);
        if (!readExact(*stream, discard, n)) {
          http.end();
          return PLAY_FAILED;
        }
        length -= n;
      }
    }
    if (padded) {
      uint8_t pad;
      if (!readExact(*stream, &pad, 1)) break;
    }
  }
  if (!formatFound || channels != 1 || bits != 16 || sampleRate < 8000 ||
      sampleRate > 48000 || !dataLength) {
    http.end();
    return PLAY_FAILED;
  }
  audioOut.setPins(PIN_I2S_BCLK, PIN_I2S_WS, PIN_I2S_DOUT);
  if (!audioOut.begin(I2S_MODE_STD, sampleRate, I2S_DATA_BIT_WIDTH_16BIT,
                      I2S_SLOT_MODE_MONO)) {
    http.end();
    return PLAY_FAILED;
  }
  uint8_t samples[512];
  PlaybackAction result = PLAY_DONE;
  while (dataLength) {
    TapEvent tap = pollButton();
    if (tap == TAP_TRIPLE) { result = PLAY_STOP; break; }
    if (tap == TAP_DOUBLE) { result = PLAY_RESTART; break; }
    size_t n = min(uint32_t(sizeof(samples)), dataLength);
    n = stream->readBytes(samples, n);
    if (!n) { result = PLAY_FAILED; break; }
    if (audioOut.write(samples, n) != n) { result = PLAY_FAILED; break; }
    dataLength -= n;
  }
  audioOut.end();
  http.end();
  return result;
}

void playAudio(const String &path) {
  for (;;) {
    PlaybackAction action = playAudioOnce(path);
    if (action == PLAY_RESTART) continue;
    if (action == PLAY_FAILED) failVisible();
    return;
  }
}

void playEffect() {
  if (!hapticReady) return;
  haptic.setWaveform(0, 1);
  haptic.setWaveform(1, 0);
  haptic.go();
}

void buzzAnswer(uint8_t count) {
  if (!hapticReady) { failVisible(); return; }
  uint8_t i = 0;
  while (i < count) {
    TapEvent tap = pollButton();
    if (tap == TAP_TRIPLE) { haptic.stop(); return; }
    if (tap == TAP_DOUBLE) i = 0;
    playEffect();
    ++i;
    unsigned long started = millis();
    while (millis() - started < 310) {
      tap = pollButton();
      if (tap == TAP_TRIPLE) { haptic.stop(); return; }
      if (tap == TAP_DOUBLE) i = 0;
      delay(10);
    }
  }
}

void handleReply(const String &body) {
  JsonDocument reply;
  if (deserializeJson(reply, body) || String(reply["status"] | "") != "ok") {
    failVisible();
    return;
  }
  String kind = reply["kind"] | "";
  String action = reply["action"] | "";
  if (action == "context_only") { blink(2); return; }
  if (action != "answer") { failVisible(); return; }
  if (kind == "mcq") {
    int index = reply["answer_index"] | 0;
    if (index < 1 || index > 8) { failVisible(); return; }
    buzzAnswer(index);
  } else if (kind == "frq") {
    String path = reply["audio_path"] | "";
    if (!path.startsWith("/v1/audio/")) { failVisible(); return; }
    playAudio(path);
  } else {
    failVisible();
  }
}

void captureAndAsk() {
  if (!cameraReady || !ensureWifi()) { failVisible(); return; }
  digitalWrite(PIN_LED, HIGH);
  camera_fb_t *frame = esp_camera_fb_get();
  digitalWrite(PIN_LED, LOW);
  if (!frame || frame->format != PIXFORMAT_JPEG || frame->len > 2000000) {
    if (frame) esp_camera_fb_return(frame);
    failVisible();
    return;
  }
  WiFiClientSecure tls;
  tls.setCACert(ROOT_CA);
  HTTPClient http;
  if (!http.begin(tls, String(SERVER_BASE_URL) + "/v1/capture?voice=1")) {
    esp_camera_fb_return(frame);
    failVisible();
    return;
  }
  addAuthHeaders(http);
  http.addHeader("Content-Type", "image/jpeg");
  int status = http.sendRequest("POST", frame->buf, frame->len);
  esp_camera_fb_return(frame);
  String body = status == 200 ? http.getString() : "";
  http.end();
  if (status != 200) { failVisible(); return; }
  handleReply(body);
}

void repeatLast() {
  if (!ensureWifi()) { failVisible(); return; }
  WiFiClientSecure tls;
  tls.setCACert(ROOT_CA);
  HTTPClient http;
  if (!http.begin(tls, String(SERVER_BASE_URL) + "/v1/repeat")) {
    failVisible();
    return;
  }
  addAuthHeaders(http);
  int status = http.POST((uint8_t *)nullptr, 0);
  String body = status == 200 ? http.getString() : "";
  http.end();
  if (status != 200) { failVisible(); return; }
  handleReply(body);
}

void setup() {
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, LOW);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  Serial.begin(115200);  // USB serial; D6 hardware UART TX is reserved for LED.
  Wire.begin(PIN_SDA, PIN_SCL);
  hapticReady = haptic.begin(&Wire);
  if (hapticReady) {
    haptic.useERM();
    haptic.selectLibrary(1);
    haptic.setMode(DRV2605_MODE_INTTRIG);
  }
  cameraReady = startCamera();
  if (!cameraReady || !hapticReady) failVisible();
  ensureWifi();
}

void loop() {
  TapEvent tap = pollButton();
  if (tap == TAP_SINGLE) captureAndAsk();
  else if (tap == TAP_DOUBLE) repeatLast();
  delay(10);
}

