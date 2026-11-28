# Project Analysis and Working Brief

## Product behavior

The Seeed XIAO ESP32-S3 Sense takes one still photo after a deliberate button press with a visible capture indicator. A finger in the photo selects a printed question or free-response part. The ESP32 uploads the JPEG over authenticated HTTPS to an owner-controlled backend.

The backend classifies the current target as MCQ, FRQ, context-only FRQ, or unclear. For MCQ, it returns a 1-based choice index; the ESP32 buzzes that number of times through the DRV2605L motor driver. For an answered FRQ part, the backend returns a brief spoken answer and synthesized WAV; the ESP32 plays it through a MAX98357A amplifier and speaker. A photo with no FRQ part indicated adds context without answering. The backend keeps up to eight recent compact text turns per device session in SQLite, without storing raw images.

Double press during speech restarts playback. Double press after output repeats the last answered MCQ or FRQ. Triple press during speech or buzzing stops it. A server reset endpoint clears a session when needed.

## Current implementation

- `backend/server.py`: JPEG upload, device token check, session history, Codex CLI image analysis with a JSON schema, local WAV synthesis, repeat and reset endpoints.
- `backend/prompt.txt`: question/part selection instructions and five output examples.
- `backend/test_backend.py`: local handler test with mocked Codex responses; no live Codex call.
- `backend/smoke_test.py`: live HTTPS smoke test with a supplied JPEG after deployment.
- `backend/camera-assistant.service` and `backend/Caddyfile.example`: deployment examples for a loopback Python service behind Caddy.
- `backend/camera-assistant-direct-tls.service`: service currently deployed on the VPS with direct HTTPS on TCP 443.
- `firmware/camera_assistant/camera_assistant.ino`: camera, Wi-Fi upload, MCQ buzz count, FRQ WAV playback, button gestures, and visible LED errors.
- `firmware/camera_assistant/secrets.example.h`: configuration template. Actual Wi-Fi credentials, device token, and HTTPS root CA belong in an ignored `secrets.h`.

The two BOM workbooks are present on GitHub but absent from this local workspace snapshot. Their contents have not been reviewed or modified. The parts list remains unchanged.

## Hardware map used by firmware

| Function | XIAO pin / GPIO | Status |
|---|---|---|
| Button to ground | D3 / GPIO4 | Implemented with internal pull-up |
| External visible LED and resistor | D6 / GPIO43 | Provisional; uses hardware UART TX pin |
| DRV2605L I2C | D4 / GPIO5 SDA, D5 / GPIO6 SCL | Requires breakout/motor verification |
| MAX98357A I2S | D0 / GPIO1 BCLK, D1 / GPIO2 WS, D2 / GPIO3 DIN | Requires actual amplifier and WAV playback check |
| Sense camera | Dedicated camera connector GPIOs | Configured for JPEG VGA capture; exact module to verify |
| Sense microSD | GPIO21 CS, GPIO7/8/9 SPI | Unused by initial firmware; pins remain reserved |

The D6 indicator avoids the documented GPIO21 user-LED/microSD-CS collision. Confirm LED polarity, resistor, physical placement, and whether the selected board revision allows GPIO43 for this use. The firmware can command the LED pin but cannot electrically detect a failed or disconnected LED.

## Backend and deployment decisions

The backend runs on Python 3.11+ with only standard-library dependencies. Image analysis uses Codex CLI authenticated through ChatGPT device-code sign-in; Piper's Lessac medium neural voice generates speech locally in WAV format. This flow does not require API credits or a Platform API key. The ESP32 accepts mono 16-bit PCM WAV from 8–48 kHz, including Piper's voice output. The ESP32 stores only the backend device token in its ignored local configuration and trusts the server certificate checked into `server_ca.h`. Public requests use direct HTTPS on port 443; no plain HTTP application port is exposed.

The server IP is `187.124.250.242`, running Ubuntu 26.04.1. The backend is deployed under `/opt/camera-assistant/backend` and running as a systemd service. A self-signed HTTPS certificate for the IP is pinned in the firmware trust header; its private key is only on the VPS. The OS firewall allows TCP 22 and 443. Codex CLI is installed and the service account has completed ChatGPT device-code sign-in. The image route was verified with an FRQ sample. Piper generated mono 16-bit WAV at 22.05 kHz, supported by the current ESP32 playback parser. A powered-on hardware playback test remains.

## Remaining work

1. Flash and run the updated firmware on the ESP32 and test capture, MCQ haptics, Piper FRQ audio, repeat/restart, and stop gestures on actual hardware.
2. Reconcile both BOM workbooks with the purchased parts, finalize schematic/power design, and test for brownouts under combined load.
3. Compile the ESP32 sketch with the required Arduino board support and libraries. Connect the actual parts, provision `secrets.h`, and confirm the LED, camera, Wi-Fi, haptic driver, and amplifier pinout.
4. Test MCQ finger targeting, FRQ context across photos, context-only behavior, audio restart/stop, repeat, unclear targets, and loss of Wi-Fi. Tune the prompt with real images if needed.
5. Reconcile both BOM workbooks with the actual purchased parts, finalize schematic and power design, and test for brownouts under camera/Wi-Fi/audio/haptic load.

## References

- [Seeed XIAO ESP32-S3 Sense pin map](https://wiki.seeedstudio.com/xiao_esp32s3_getting_started/)
- [Seeed camera guidance](https://wiki.seeedstudio.com/xiao_esp32s3_camera_usage/)
- [Arduino-ESP32 I2S API](https://docs.espressif.com/projects/arduino-esp32/en/latest/api/i2s.html)
- [Adafruit DRV2605 library](https://github.com/adafruit/Adafruit_DRV2605_Library)
- [OpenAI image input](https://developers.openai.com/api/docs/guides/images-vision)
- [OpenAI structured output](https://developers.openai.com/api/docs/guides/structured-outputs)
- [OpenAI text to speech](https://developers.openai.com/api/docs/guides/text-to-speech)
