"""Run with: python -m unittest backend/test_backend.py"""

import io
import json
import os
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from backend import server


def model_result(answer):
    return {
        "status": "completed",
        "output": [{
            "type": "message",
            "content": [{"type": "output_text", "text": json.dumps(answer)}],
        }],
    }


def wav_bytes():
    data = io.BytesIO()
    with wave.open(data, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(24000)
        writer.writeframes(b"\x00\x00" * 200)
    return data.getvalue()


class GatewayTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_db = server.DB_PATH
        server.DB_PATH = Path(self.temp.name) / "history.db"
        server.AUDIO.clear()
        self.env = patch.dict(os.environ, {"OPENAI_API_KEY": "fake", "DEVICE_TOKEN": "device-secret"})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        server.DB_PATH = self.old_db
        self.temp.cleanup()

    def request(self, method, path, body=b"", *, authorized=True, content_type=None):
        handler = server.Handler.__new__(server.Handler)
        handler.path = path
        handler.rfile = io.BytesIO(body)
        handler.wfile = io.BytesIO()
        headers = {"X-Session-ID": "student-1"}
        if authorized:
            headers["Authorization"] = "Bearer device-secret"
        if content_type:
            headers["Content-Type"] = content_type
        headers["Content-Length"] = str(len(body))
        handler.headers = headers
        sent = {"status": None, "content_type": None}
        handler.send_response = lambda status: sent.update(status=status)
        handler.send_header = lambda key, value: sent.update(content_type=value) if key == "Content-Type" else None
        handler.end_headers = lambda: None
        if method == "GET":
            handler.do_GET()
        else:
            handler.do_POST()
        return sent["status"], sent["content_type"], handler.wfile.getvalue()

    def test_context_answer_audio_repeat_and_reset(self):
        jpeg = b"\xff\xd8image-bytes\xff\xd9"
        context = {
            "kind": "frq", "action": "context_only", "question_id": "2",
            "part_id": "", "context_summary": "Question 2: graph y=2x+1.",
            "answer_index": None, "speech_text": "",
        }
        answer = {
            "kind": "frq", "action": "answer", "question_id": "2",
            "part_id": "b", "context_summary": "Question 2: graph y=2x+1, part b.",
            "answer_index": None, "speech_text": "Plot zero one and one three.",
        }
        mcq = {
            "kind": "mcq", "action": "answer", "question_id": "7",
            "part_id": "", "context_summary": "Question 7: choice C is correct.",
            "answer_index": 3, "speech_text": "",
        }
        responses = iter([context, answer, mcq])
        histories = []

        def fake_openai(path, payload, *, audio=False):
            if path == "audio/speech":
                self.assertEqual(payload["response_format"], "wav")
                return wav_bytes()
            histories.append(payload["input"][0]["content"][0]["text"])
            return model_result(next(responses))

        with patch.object(server, "openai_request", fake_openai):
            status, _, _ = self.request("POST", "/v1/capture", jpeg, authorized=False, content_type="image/jpeg")
            self.assertEqual(status, 401)
            status, _, raw = self.request("POST", "/v1/capture?voice=1", jpeg, content_type="image/jpeg")
            self.assertEqual(status, 200)
            first = json.loads(raw)
            self.assertEqual(first["action"], "context_only")
            self.assertIsNone(first["audio_path"])

            status, _, raw = self.request("POST", "/v1/capture?voice=1", jpeg, content_type="image/jpeg")
            self.assertEqual(status, 200)
            second = json.loads(raw)
            self.assertEqual(second["speech_text"], answer["speech_text"])
            self.assertIn("/v1/audio/", second["audio_path"])
            self.assertIn("Question 2: graph y=2x+1.", histories[1])
            status, content_type, audio = self.request("GET", second["audio_path"])
            self.assertEqual((status, content_type), (200, "audio/wav"))
            self.assertTrue(audio.startswith(b"RIFF"))

            status, _, raw = self.request("POST", "/v1/repeat")
            self.assertEqual(status, 200)
            self.assertIn("/v1/audio/", json.loads(raw)["audio_path"])

            status, _, raw = self.request("POST", "/v1/capture?voice=1", jpeg, content_type="image/jpeg")
            self.assertEqual(status, 200)
            third = json.loads(raw)
            self.assertEqual((third["kind"], third["answer_index"], third["audio_path"]), ("mcq", 3, None))
            status, _, raw = self.request("POST", "/v1/repeat")
            self.assertEqual(json.loads(raw)["answer_index"], 3)
            status, _, _ = self.request("POST", "/v1/session/reset")
            self.assertEqual(status, 200)
            status, _, raw = self.request("POST", "/v1/repeat")
            self.assertEqual((status, json.loads(raw)["error"]), (404, "no_previous_answer"))


if __name__ == "__main__":
    unittest.main()

