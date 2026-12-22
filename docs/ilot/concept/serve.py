"""Serves the concept scenes of Ilot and saves their captures.

    python serve.py [port]

GET serves docs/ilot (the scenes are at /concept/index.html?scene=1, 2 or 3).
POST /save?name=<file>.png with a data URL body writes docs/ilot/img/<file>.png.
"""

import base64
import http.server
import pathlib
import re
import sys
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
IMG = ROOT / "img"


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_POST(self):
        url = urllib.parse.urlparse(self.path)
        name = urllib.parse.parse_qs(url.query).get("name", [""])[0]
        if url.path != "/save" or not re.fullmatch(r"[a-z0-9_-]+\.png", name):
            self.send_error(400, "POST /save?name=<file>.png")
            return
        body = self.rfile.read(int(self.headers.get("Content-Length", "0"))).decode()
        data = base64.b64decode(body.split(",", 1)[-1])
        IMG.mkdir(exist_ok=True)
        (IMG / name).write_bytes(data)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(f"saved {name} ({len(data)} bytes)".encode())

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
