# Image gateway backend

The XIAO ESP32-S3 Sense uploads a JPEG after a deliberate, visibly indicated capture. This Python 3.11+ server runs the Codex CLI with the ChatGPT account sign-in and a constrained JSON schema, then returns an MCQ or FRQ result. It keeps compact history in SQLite for one-question-at-a-time FRQs. Answered FRQs are converted to WAV locally with Piper's `en_US-lessac-medium` neural voice; no OpenAI Platform API key or API credits are needed. Images are held in a temporary file only while Codex analyzes the capture.

## Device protocol

- `POST /v1/capture?voice=1` with `Content-Type: image/jpeg`, `Authorization: Bearer <DEVICE_TOKEN>`, `X-Session-ID: my-device`, and a JPEG body of at most 2,000,000 bytes.
- MCQ response: `{"status":"ok","kind":"mcq","action":"answer","question_id":"7","part_id":"","context_summary":"...","answer_index":3,"speech_text":"","audio_path":null}`. The ESP32 buzzes three times for choice C.
- FRQ context response: `{"status":"ok","kind":"frq","action":"context_only","question_id":"2","part_id":"","context_summary":"...","answer_index":null,"speech_text":"","audio_path":null}`. This saves context but gives no answer.
- FRQ part response: `{"status":"ok","kind":"frq","action":"answer","question_id":"2","part_id":"b","context_summary":"...","answer_index":null,"speech_text":"Plot (0, 1) and (1, 3).","audio_path":"/v1/audio/..."}`.
- Unclear target response: `{"status":"ok","kind":"unknown","action":"unclear","question_id":"","part_id":"","context_summary":"","answer_index":null,"speech_text":"","audio_path":null}`. The device signals a visible error and should take a clearer image.
- `GET <audio_path>` with the same bearer token returns `audio/wav`; paths expire after five minutes. The ESP32 must parse the WAV header and play its PCM samples over I2S to the MAX98357A.
- `POST /v1/repeat` with the bearer token and same session ID returns the latest answered MCQ or FRQ, generating a fresh WAV for FRQ. `POST /v1/session/reset` clears that session's history.
- `GET /health` returns `{"status":"ok"}` without credentials.
- Errors return a JSON `error` code with an HTTP error status. The ESP32 should show a visible failure pattern and never treat an error as capture success.

The backend accepts one still image per request. It does not control the camera, indicator, motor, or speaker directly; ESP32 firmware must do those jobs. The device must illuminate its capture indicator before taking or uploading the image.

## Required setup

1. Install Codex CLI and Piper TTS in a Python virtual environment on the server. Download the `en_US-lessac-medium` voice model. Sign in to Codex as the service account with `codex login --device-auth`, then verify with `codex login status`.
2. Generate a long random `DEVICE_TOKEN`, provision the same value on the ESP32 and server, and keep it out of Git. Set `CODEX_BIN`, `CODEX_MODEL`, `CODEX_HOME`, `PIPER_PYTHON`, and `PIPER_MODEL` in the service environment. Codex auth state and the voice model must be readable by the backend service account.
3. Review `prompt.txt`, which contains the owner's MCQ/FRQ behavior and five output examples. Adjust it as the use case evolves.
4. Run `python3 server.py` from `backend/` for local development. By default it listens on `127.0.0.1:8080`; it is not public.

Run `python3 -m unittest backend/test_backend.py` from the repository root for a local test with mocked AI responses. After HTTPS deployment, set `DEVICE_TOKEN` in the environment and run `python3 backend/smoke_test.py --url https://your-domain --image path/to/consented-test.jpg` to exercise health, image analysis, and WAV retrieval.

## VPS deployment

The included systemd unit expects code at `/opt/camera-assistant/backend`, a dedicated `cameraassistant` service user, and a protected `/etc/camera-assistant.env`. Copy the unit to `/etc/systemd/system/camera-assistant.service`, reload systemd, enable, and start it. The service binds to loopback only.

Use `Caddyfile.example` as a starting point for a public HTTPS endpoint. Point a DNS hostname at the VPS, replace `camera.example.com`, and have Caddy proxy HTTPS traffic to `127.0.0.1:8080`. Allow inbound TCP 80 and 443 in the VPS provider firewall and OS firewall, keeping SSH access allowed. Do not expose port 8080 directly or send the bearer token and images over plain HTTP.

The current VPS at `187.124.250.242` uses the alternative `camera-assistant-direct-tls.service` on TCP 443 with a certificate specific to the server IP. Its public certificate is in `server_ca.pem` and `firmware/camera_assistant/server_ca.h`; the private key stays only on the VPS. The ESP32 verifies this certificate explicitly. The certificate expires November 28, 2027 and must be renewed along with the firmware trust header. The Python service runs as a dedicated `cameraassistant` user and stores history under `/var/lib/camera-assistant/`.

The service is deployed on `187.124.250.242`; the HTTPS `/health` endpoint is reachable externally. Codex CLI uses the service account's ChatGPT sign-in and Piper's Lessac medium neural voice generates speech locally. The ESP32 playback parser accepts the generated mono 16-bit, 22.05 kHz WAV. The ignored local API key remains unused. To run the live smoke test against this IP, pass `--ca backend/server_ca.pem`. The VPS OS firewall allows SSH on TCP 22 and HTTPS on TCP 443; no plain HTTP application port is exposed.

## Prompt contract

The prompt identifies the pointed question or part, handles context-only FRQ images, and requests one JSON object. The backend validates `kind`, `action`, `question_id`, `part_id`, `context_summary`, `answer_index`, and `speech_text`. History keeps the eight latest compact turns per session; raw images are deleted after each Codex call.

## API references

- [Codex CLI](https://github.com/openai/codex)
