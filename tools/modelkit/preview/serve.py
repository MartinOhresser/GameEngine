"""Serves the repository for the model preview, and saves its captures.

    python3 tools/modelkit/preview/serve.py [port]       (8766 by default)

Then open, for example:
    http://127.0.0.1:8766/tools/modelkit/preview/index.html?models=build/modelkit-demo/models.json

GET serves the repository. POST /save?path=<folder/name>.png with a data URL body writes that PNG
inside the repository, and a JPEG beside it (quality 88) when Pillow is installed.
"""

from __future__ import annotations

import base64
import http.server
import io
import pathlib
import re
import sys
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[3]


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_POST(self):
        url = urllib.parse.urlparse(self.path)
        rel = urllib.parse.parse_qs(url.query).get("path", [""])[0]
        if url.path != "/save" or not re.fullmatch(r"[A-Za-z0-9_./-]+\.png", rel) or ".." in rel:
            self.send_error(400, "POST /save?path=<folder/name>.png")
            return
        body = self.rfile.read(int(self.headers.get("Content-Length", "0"))).decode()
        data = base64.b64decode(body.split(",", 1)[-1])
        target = ROOT / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        message = f"saved {rel} ({len(data)} bytes)"
        try:
            from PIL import Image
            jpg = target.with_suffix(".jpg")
            Image.open(io.BytesIO(data)).convert("RGB").save(jpg, quality=88, optimize=True, progressive=True)
            message = f"saved {jpg.relative_to(ROOT).as_posix()} ({jpg.stat().st_size} bytes)"
        except ImportError:
            target.write_bytes(data)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(message.encode())

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        if "POST" in (args[0] if args else ""):
            super().log_message(fmt, *args)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8766
    print(f"serving {ROOT} on http://127.0.0.1:{port}/")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
