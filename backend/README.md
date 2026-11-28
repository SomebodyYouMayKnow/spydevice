# Image gateway backend

The XIAO ESP32-S3 Sense uploads a JPEG after a deliberate, visibly indicated capture. This Python 3.11+ server sends the image to the OpenAI Responses API and returns speech text plus a haptic command. If requested, it also creates a WAV file with OpenAI text-to-speech and offers it to the device for a short time. Images are not written to disk.

## Device protocol

- `POST /v1/capture?voice=1` with `Content-Type: image/jpeg`, `Authorization: Bearer <DEVICE_TOKEN>`, and a JPEG body of at most 2,000,000 bytes.
- Response: `{"status":"ok","speech_text":"...","haptic":"short","audio_path":"/v1/audio/..."}`. Haptic values are `none`, `short`, `double`, or `long`. With `voice=0` or no speech, `audio_path` is `null`.
- `GET <audio_path>` with the same bearer token returns `audio/wav`; paths expire after five minutes. The ESP32 must parse the WAV header and play its PCM samples over I2S to the MAX98357A.
- `GET /health` returns `{"status":"ok"}` without credentials.
- Errors return a JSON `error` code with an HTTP error status. The ESP32 should show a visible failure pattern and never treat an error as capture success.

The backend accepts one still image per request. It does not control the camera, indicator, motor, or speaker directly; ESP32 firmware must do those jobs. The device must illuminate its capture indicator before taking or uploading the image.

## Required setup

1. Create an OpenAI API project key and place it in `OPENAI_API_KEY` on the server. Codex/ChatGPT sign-in is not a server API credential. Eligible ChatGPT Pro or Business plans may have API credits after linking to an API organization.
2. Generate a long random `DEVICE_TOKEN`, provision the same value on the ESP32 and server, and keep it out of Git. Store server values in `/etc/camera-assistant.env` or an equivalent protected environment file, using `.env.example` as a template.
3. Replace `prompt.txt`'s `TODO:` line with the owner's actual instructions. Until then, capture requests return `503 prompt_not_configured`.
4. Run `python3 server.py` from `backend/` for local development. By default it listens on `127.0.0.1:8080`; it is not public.

## VPS deployment

The included systemd unit expects code at `/opt/camera-assistant/backend`, a dedicated `cameraassistant` service user, and a protected `/etc/camera-assistant.env`. Copy the unit to `/etc/systemd/system/camera-assistant.service`, reload systemd, enable, and start it. The service binds to loopback only.

Use `Caddyfile.example` as a starting point for a public HTTPS endpoint. Point a DNS hostname at the VPS, replace `camera.example.com`, and have Caddy proxy HTTPS traffic to `127.0.0.1:8080`. Allow inbound TCP 80 and 443 in the VPS provider firewall and OS firewall, keeping SSH access allowed. Do not expose port 8080 directly or send the bearer token and images over plain HTTP.

The previous SSH warning for `187.124.250.242` must be resolved by verifying the new server host fingerprint through the hosting provider console before connecting or changing its firewall. The server's OS, DNS name, and API key are not yet available in this workspace, so deployment and opening the external port remain pending.

## Prompt contract

The owner's prompt should define what the camera assistant should describe, how brief the spoken answer should be, and which haptic patterns mean what. The API enforces two output fields: `speech_text` and `haptic`. The backend limits speech text to 500 characters and model output to 160 tokens.

## API references

- [OpenAI image inputs](https://developers.openai.com/api/docs/guides/images-vision)
- [Structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [Text to speech](https://developers.openai.com/api/docs/guides/text-to-speech)
- [API key quickstart](https://developers.openai.com/api/docs/quickstart)

