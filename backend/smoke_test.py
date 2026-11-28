"""Live HTTPS smoke test. Requires a user-supplied JPEG and device token."""

import argparse
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True, help="HTTPS base URL, e.g. https://camera.example.com")
    parser.add_argument("--image", required=True, type=Path, help="A consent-based JPEG test image")
    parser.add_argument("--session", default="smoke-test")
    args = parser.parse_args()
    token = os.getenv("DEVICE_TOKEN")
    if not token:
        parser.error("Set DEVICE_TOKEN in the environment; do not put it on the command line.")
    if not args.url.startswith("https://"):
        parser.error("Use an HTTPS URL.")
    base = args.url.rstrip("/")
    with urlopen(base + "/health", timeout=10) as response:
        print("health:", response.status, response.read().decode())
    data = args.image.read_bytes()
    request = Request(
        base + "/v1/capture?voice=1",
        data=data,
        headers={
            "Authorization": "Bearer " + token,
            "X-Session-ID": args.session,
            "Content-Type": "image/jpeg",
        },
        method="POST",
    )
    with urlopen(request, timeout=120) as response:
        answer = json.load(response)
    print("capture:", json.dumps(answer, indent=2))
    path = answer.get("audio_path")
    if path:
        audio_request = Request(base + path, headers={"Authorization": "Bearer " + token})
        with urlopen(audio_request, timeout=30) as response:
            print("audio:", response.status, response.headers.get("Content-Type"),
                  response.headers.get("Content-Length"), response.read(4))


if __name__ == "__main__":
    main()

