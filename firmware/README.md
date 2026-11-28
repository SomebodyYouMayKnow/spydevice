# XIAO ESP32-S3 Sense firmware

This Arduino sketch captures one JPEG per single button press, uploads it to the backend over HTTPS, buzzes the correct MCQ choice index (1-based), and plays FRQ WAV speech over I2S. A double press after an answer asks the backend to repeat the last answer; a double press during speech restarts it. A triple press during speech or buzzing stops playback. Context-only FRQ images get two quick LED flashes and no answer. Errors get four flashes.

## Hardware pins

| Function | XIAO pin | GPIO |
|---|---:|---:|
| Shutter button to GND | D3 | 4 |
| External visible LED with resistor | D6 | 43 |
| DRV2605L SDA/SCL | D4/D5 | 5/6 |
| MAX98357A BCLK/WS/DIN | D0/D1/D2 | 1/2/3 |

D6 normally serves hardware UART TX, so this sketch uses USB Serial and reserves D6 for the external indicator. The Sense microSD pins, including GPIO21, remain free. Confirm LED polarity and current-limiting resistor before wiring. The firmware drives the LED pin high during capture; it cannot detect a physically disconnected or burned-out LED, so verify the indicator in the assembled device.

## Build

1. Install the Seeed XIAO ESP32-S3 Sense board support in Arduino IDE with a current Arduino-ESP32 3.x core. Enable PSRAM.
2. Install ArduinoJson 7 and Adafruit DRV2605 libraries.
3. Copy `camera_assistant/secrets.example.h` to `camera_assistant/secrets.h`, then set Wi-Fi, HTTPS server URL, device token, session ID, and the root CA certificate validating that server. Do not commit this file.
4. Confirm the physical camera module matches the Seeed Sense pinout, connect the haptic motor through its driver and the speaker across the amplifier outputs, then flash the sketch.
5. Test the visible LED, single capture, MCQ buzzer count, FRQ audio, double press repeat/restart, and triple press stop on actual hardware.

The server must be reachable through a valid HTTPS certificate. The sketch does not disable TLS certificate checking. A WAV response must be mono, 16-bit PCM at 8–48 kHz; the backend requests WAV from OpenAI, but its actual format still needs a hardware integration check.

## Server protocol

See [backend/README.md](../backend/README.md). The fixed `SESSION_ID` keeps FRQ context across captures and device restarts. Send an authorized `POST /v1/session/reset` with that session header to clear history when starting a completely new working session.

## Sources

- [Seeed camera pin guidance](https://wiki.seeedstudio.com/xiao_esp32s3_camera_usage/)
- [Arduino-ESP32 I2S API](https://docs.espressif.com/projects/arduino-esp32/en/latest/api/i2s.html)
- [Adafruit DRV2605 library](https://github.com/adafruit/Adafruit_DRV2605_Library)

