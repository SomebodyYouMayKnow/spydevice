"""Minimal device image gateway. Python 3.11+, standard library only."""

from contextlib import contextmanager
import hmac
import json
import os
import re
import secrets
import ssl
import sqlite3
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

PROMPT_FILE = Path(__file__).with_name("prompt.txt")
DB_PATH = Path(os.getenv("HISTORY_DB", str(Path(__file__).with_name("history.db"))))
MAX_IMAGE_BYTES = 2_000_000
AUDIO_TTL_SECONDS = 300
AUDIO = {}
AUDIO_LOCK = threading.Lock()
ACTIVE_AI = threading.BoundedSemaphore(2)
MODEL = os.getenv("CODEX_MODEL", "gpt-6-astra")
CODEX_BIN = os.getenv("CODEX_BIN", "codex")
PIPER_PYTHON = os.getenv("PIPER_PYTHON", "/opt/camera-assistant/tts-venv/bin/python")
PIPER_MODEL = os.getenv("PIPER_MODEL", "/var/lib/camera-assistant/voices/en_US-lessac-medium.onnx")
DB_LOCK = threading.Lock()


@contextmanager
def database():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.execute(
        "CREATE TABLE IF NOT EXISTS turns "
        "(id INTEGER PRIMARY KEY, session TEXT NOT NULL, created REAL NOT NULL, "
        "kind TEXT NOT NULL, action TEXT NOT NULL, question_id TEXT NOT NULL, "
        "part_id TEXT NOT NULL, context_summary TEXT NOT NULL, "
        "answer_index INTEGER, speech_text TEXT NOT NULL)"
    )
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def history_for(session):
    with DB_LOCK, database() as connection:
        rows = connection.execute(
            "SELECT kind, action, question_id, part_id, context_summary, answer_index, speech_text "
            "FROM turns WHERE session=? ORDER BY id DESC LIMIT 8", (session,)
        ).fetchall()
    keys = ("kind", "action", "question_id", "part_id", "context_summary", "answer_index", "speech_text")
    return [dict(zip(keys, row)) for row in reversed(rows)]


def save_turn(session, answer):
    with DB_LOCK, database() as connection:
        connection.execute(
            "INSERT INTO turns (session, created, kind, action, question_id, part_id, "
            "context_summary, answer_index, speech_text) VALUES (?,?,?,?,?,?,?,?,?)",
            (session, time.time(), *(answer[key] for key in (
                "kind", "action", "question_id", "part_id", "context_summary", "answer_index", "speech_text"
            ))),
        )
        connection.execute(
            "DELETE FROM turns WHERE session=? AND id NOT IN "
            "(SELECT id FROM turns WHERE session=? ORDER BY id DESC LIMIT 12)",
            (session, session),
        )


def last_answer_for(session):
    with DB_LOCK, database() as connection:
        row = connection.execute(
            "SELECT kind, action, question_id, part_id, context_summary, answer_index, speech_text "
            "FROM turns WHERE session=? AND action='answer' ORDER BY id DESC LIMIT 1", (session,)
        ).fetchone()
    if row is None:
        return None
    keys = ("kind", "action", "question_id", "part_id", "context_summary", "answer_index", "speech_text")
    return dict(zip(keys, row))


def store_audio(wav):
    audio_id = secrets.token_urlsafe(18)
    with AUDIO_LOCK:
        for key, (created, _) in list(AUDIO.items()):
            if time.time() - created > AUDIO_TTL_SECONDS:
                del AUDIO[key]
        while len(AUDIO) >= 16:
            del AUDIO[next(iter(AUDIO))]
        AUDIO[audio_id] = (time.time(), wav)
    return "/v1/audio/" + audio_id


def codex_run(image, prompt):
    with tempfile.TemporaryDirectory(prefix="camera-capture-") as directory:
        photo = Path(directory) / "capture.jpg"
        schema = Path(directory) / "answer-schema.json"
        output = Path(directory) / "answer.json"
        photo.write_bytes(image)
        schema.write_text(json.dumps({
            "type": "object", "additionalProperties": False,
            "properties": {
                "kind": {"type": "string", "enum": ["mcq", "frq", "unknown"]},
                "action": {"type": "string", "enum": ["answer", "context_only", "unclear"]},
                "question_id": {"type": "string"}, "part_id": {"type": "string"},
                "context_summary": {"type": "string"},
                "answer_index": {"type": ["integer", "null"]},
                "speech_text": {"type": "string"},
            },
            "required": ["kind", "action", "question_id", "part_id", "context_summary", "answer_index", "speech_text"],
        }), encoding="utf-8")
        command = [CODEX_BIN, "exec", "--model", MODEL, "--ephemeral", "--skip-git-repo-check",
                   "--sandbox", "read-only", "--output-schema", str(schema),
                   "--output-last-message", str(output), "--image", str(photo), "-"]
        result = subprocess.run(command, input=prompt, text=True, capture_output=True,
                                timeout=150, check=False)
        if result.returncode or not output.is_file():
            raise RuntimeError("codex_run_failed")
        return json.loads(output.read_text(encoding="utf-8"))


def analyze(image, history):
    prompt = PROMPT_FILE.read_text(encoding="utf-8").strip()
    if not prompt or prompt.startswith("TODO:"):
        raise ValueError("prompt_not_configured")
    prompt += ("\n\nPrevious captures in this session, oldest first, as compact text context: "
               + json.dumps(history, ensure_ascii=False)
               + "\nAnalyze the CURRENT image and the finger's CURRENT target. "
                 "Use prior context only for the same question. Return only one JSON object.")
    answer = codex_run(image, prompt)
    if answer.get("kind") not in {"mcq", "frq", "unknown"} or answer.get("action") not in {"answer", "context_only", "unclear"}:
        raise RuntimeError("invalid_classification")
    for key in ("question_id", "part_id", "context_summary", "speech_text"):
        if not isinstance(answer.get(key), str):
            raise RuntimeError("invalid_model_field")
    answer["context_summary"] = answer["context_summary"][:1000]
    answer["speech_text"] = answer["speech_text"][:500]
    index = answer.get("answer_index")
    if answer["action"] == "answer" and answer["kind"] == "mcq":
        if type(index) is not int or not 1 <= index <= 8:
            raise RuntimeError("invalid_answer_index")
        answer["speech_text"] = ""
    elif answer["action"] == "answer" and answer["kind"] == "frq":
        if not answer["speech_text"]:
            raise RuntimeError("missing_speech")
        answer["answer_index"] = None
    else:
        answer["answer_index"] = None
        answer["speech_text"] = ""
    return answer


def synthesize(speech):
    with tempfile.TemporaryDirectory(prefix="camera-speech-") as directory:
        output = Path(directory) / "speech.wav"
        subprocess.run([PIPER_PYTHON, "-m", "piper", "-m", PIPER_MODEL,
                        "-f", str(output), "--", speech],
                       capture_output=True, timeout=20, check=True)
        wav = output.read_bytes()
        if len(wav) < 44 or not wav.startswith(b"RIFF") or b"WAVE" not in wav[:12]:
            raise RuntimeError("invalid_speech_wav")
        return wav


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
        if url.path == "/v1/session/reset":
            if not self.authorized():
                self.reply(401, {"error": "unauthorized"})
                return
            session = self.headers.get("X-Session-ID", "default")
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", session):
                self.reply(400, {"error": "invalid_session_id"})
                return
            with DB_LOCK, database() as connection:
                connection.execute("DELETE FROM turns WHERE session=?", (session,))
            self.reply(200, {"status": "ok"})
            return
        if url.path == "/v1/repeat":
            if not self.authorized():
                self.reply(401, {"error": "unauthorized"})
                return
            session = self.headers.get("X-Session-ID", "default")
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", session):
                self.reply(400, {"error": "invalid_session_id"})
                return
            answer = last_answer_for(session)
            if answer is None:
                self.reply(404, {"error": "no_previous_answer"})
                return
            if answer["kind"] == "frq" and answer["speech_text"]:
                try:
                    path = store_audio(synthesize(answer["speech_text"]))
                except (subprocess.SubprocessError, OSError):
                    self.reply(502, {"error": "speech_unavailable"})
                    return
            else:
                path = None
            self.reply(200, {"status": "ok", **answer, "audio_path": path})
            return
        if url.path != "/v1/capture":
            self.reply(404, {"error": "not_found"})
            return
        if not self.authorized():
            self.reply(401, {"error": "unauthorized"})
            return
        session = self.headers.get("X-Session-ID", "default")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", session):
            self.reply(400, {"error": "invalid_session_id"})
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
        if not ACTIVE_AI.acquire(blocking=False):
            self.reply(429, {"error": "server_busy"})
            return
        try:
            answer = analyze(image, history_for(session))
            save_turn(session, answer)
            audio_path = None
            wants_voice = parse_qs(url.query).get("voice", ["0"]) == ["1"]
            if wants_voice and answer["kind"] == "frq" and answer["action"] == "answer":
                audio_path = store_audio(synthesize(answer["speech_text"]))
            self.reply(200, {"status": "ok", **answer, "audio_path": audio_path})
        except ValueError as error:
            if str(error) == "prompt_not_configured":
                self.reply(503, {"error": "prompt_not_configured"})
            else:
                self.reply(502, {"error": "invalid_model_reply"})
        except (subprocess.SubprocessError, RuntimeError, json.JSONDecodeError,
                sqlite3.Error, OSError):
            self.reply(502, {"error": "ai_service_unavailable"})
        finally:
            ACTIVE_AI.release()


def main():
    if not os.getenv("DEVICE_TOKEN"):
        raise SystemExit("Set DEVICE_TOKEN before starting the server")
    host = os.getenv("BIND_HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8080"))
    with database():
        pass
    server = ThreadingHTTPServer((host, port), Handler)
    cert = os.getenv("TLS_CERT_FILE")
    key = os.getenv("TLS_KEY_FILE")
    if bool(cert) != bool(key):
        raise SystemExit("Set both TLS_CERT_FILE and TLS_KEY_FILE, or neither")
    if cert:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(cert, key)
        server.socket = context.wrap_socket(server.socket, server_side=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
