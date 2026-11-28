"""Minimal device image gateway. Python 3.11+, standard library only."""

import base64
import hmac
import json
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen

PROMPT_FILE = Path(__file__).with_name("prompt.txt")
MAX_IMAGE_BYTES = 2_000_000
AUDIO_TTL_SECONDS = 300
AUDIO = {}
AUDIO_LOCK = threading.Lock()
ACTIVE_AI = threading.BoundedSemaphore(2)
MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
TTS_MODEL = os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts")
TTS_VOICE = os.getenv("OPENAI_TTS_VOICE", "coral")


def openai_request(path, payload, *, audio=False):
    key = os.environ["OPENAI_API_KEY"]
    request = Request(
        "https://api.openai.com/v1/" + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=90) as response:
        body = response.read()
    return body if audio else json.loads(body)


def analyze(image):
    prompt = PROMPT_FILE.read_text(encoding="utf-8").strip()
    if not prompt or prompt.startswith("TODO:"):
        raise ValueError("prompt_not_configured")
    image_url = "data:image/jpeg;base64," + base64.b64encode(image).decode("ascii")
    result = openai_request(
        "responses",
        {
            "model": MODEL,
            "store": False,
            "instructions": prompt,
            "input": [
                {
                    "role": "user",
                    "content": [
                        {"type": "input_text", "text": "Analyze this deliberate still capture for the device user."},
                        {"type": "input_image", "image_url": image_url, "detail": "auto"},
                    ],
                }
            ],
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "device_reply",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "speech_text": {"type": "string"},
                            "haptic": {"type": "string", "enum": ["none", "short", "double", "long"]},
                        },
                        "required": ["speech_text", "haptic"],
                        "additionalProperties": False,
                    },
                }
            },
            "max_output_tokens": 160,
        },
    )
    if result.get("status") != "completed":
        raise RuntimeError("model_response_incomplete")
    output = [
        part["text"]
        for item in result.get("output", [])
        if item.get("type") == "message"
        for part in item.get("content", [])
        if part.get("type") == "output_text"
    ]
    if not output:
        raise RuntimeError("model_returned_no_text")
    answer = json.loads("".join(output))
    if answer.get("haptic") not in {"none", "short", "double", "long"}:
        raise RuntimeError("invalid_haptic")
    speech = answer.get("speech_text")
    if not isinstance(speech, str):
        raise RuntimeError("invalid_speech")
    answer["speech_text"] = speech[:500]
    return answer


def synthesize(speech):
    return openai_request(
        "audio/speech",
        {"model": TTS_MODEL, "voice": TTS_VOICE, "input": speech, "response_format": "wav"},
        audio=True,
    )


class Handler(BaseHTTPRequestHandler):
    server_version = "CameraAssistant/0.1"

    def reply(self, status, payload):
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        expected = os.getenv("DEVICE_TOKEN", "")
        supplied = self.headers.get("Authorization", "")
        return bool(expected) and hmac.compare_digest(supplied, "Bearer " + expected)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/health":
            self.reply(200, {"status": "ok"})
            return
        if not self.authorized():
            self.reply(401, {"error": "unauthorized"})
            return
        if not path.startswith("/v1/audio/"):
            self.reply(404, {"error": "not_found"})
            return
        audio_id = path.removeprefix("/v1/audio/")
        with AUDIO_LOCK:
            for key, (created, _) in list(AUDIO.items()):
                if time.time() - created > AUDIO_TTL_SECONDS:
                    del AUDIO[key]
            entry = AUDIO.get(audio_id)
        if entry is None:
            self.reply(404, {"error": "audio_expired"})
            return
        body = entry[1]
        self.send_response(200)
        self.send_header("Content-Type", "audio/wav")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        url = urlsplit(self.path)
        if url.path != "/v1/capture":
            self.reply(404, {"error": "not_found"})
            return
        if not self.authorized():
            self.reply(401, {"error": "unauthorized"})
            return
        if self.headers.get("Content-Type", "").split(";")[0].strip() != "image/jpeg":
            self.reply(415, {"error": "jpeg_required"})
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self.reply(411, {"error": "content_length_required"})
            return
        if not 4 <= length <= MAX_IMAGE_BYTES:
            self.reply(413, {"error": "image_size_invalid"})
            return
        image = self.rfile.read(length)
        if len(image) != length or not image.startswith(b"\xff\xd8") or not image.endswith(b"\xff\xd9"):
            self.reply(400, {"error": "invalid_jpeg"})
            return
        if not os.getenv("OPENAI_API_KEY"):
            self.reply(503, {"error": "openai_key_not_configured"})
            return
        if not ACTIVE_AI.acquire(blocking=False):
            self.reply(429, {"error": "server_busy"})
            return
        try:
            answer = analyze(image)
            audio_path = None
            wants_voice = parse_qs(url.query).get("voice", ["0"]) == ["1"]
            if wants_voice and answer["speech_text"]:
                wav = synthesize(answer["speech_text"])
                audio_id = secrets.token_urlsafe(18)
                with AUDIO_LOCK:
                    for key, (created, _) in list(AUDIO.items()):
                        if time.time() - created > AUDIO_TTL_SECONDS:
                            del AUDIO[key]
                    while len(AUDIO) >= 16:
                        del AUDIO[next(iter(AUDIO))]
                    AUDIO[audio_id] = (time.time(), wav)
                audio_path = "/v1/audio/" + audio_id
            self.reply(200, {"status": "ok", **answer, "audio_path": audio_path})
        except ValueError as error:
            if str(error) == "prompt_not_configured":
                self.reply(503, {"error": "prompt_not_configured"})
            else:
                self.reply(502, {"error": "invalid_model_reply"})
        except (HTTPError, URLError, TimeoutError, RuntimeError, json.JSONDecodeError):
            self.reply(502, {"error": "ai_service_unavailable"})
        finally:
            ACTIVE_AI.release()


def main():
    if not os.getenv("DEVICE_TOKEN"):
        raise SystemExit("Set DEVICE_TOKEN before starting the server")
    host = os.getenv("BIND_HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8080"))
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()

