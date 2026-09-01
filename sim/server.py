"""Read-only HTTP server that exposes an unpacked firmware tree to the simulator."""
from __future__ import annotations

import json
import mimetypes
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from zkfw import ftu

_STATIC = Path(__file__).resolve().parent


def make_handler(tree: Path):
    tree = Path(tree).resolve()
    ui_dir = tree / "ui"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_a):  # quiet
            pass

        def _send(self, status, body: bytes, ctype="application/octet-stream"):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def do_GET(self):
            u = urlparse(self.path)
            p = u.path
            if p in ("/", "/index.html"):
                return self._send(200, (_STATIC / "index.html").read_bytes(),
                                  "text/html; charset=utf-8")
            if p in ("/app.js", "/app.css"):
                ct = "text/javascript" if p.endswith(".js") else "text/css"
                return self._send(200, (_STATIC / p.lstrip("/")).read_bytes(), ct)
            if p == "/api/layout":
                data = ftu.decode(ui_dir / "main.ftu").data
                return self._send(200, json.dumps(data).encode(), "application/json")
            if p == "/api/translations":
                lang = (parse_qs(u.query).get("lang") or ["en_US"])[0]
                f = tree / "tr" / f"{lang}.json"
                if not f.is_file():
                    return self._send(404, b"no such language")
                return self._send(200, f.read_bytes(), "application/json; charset=utf-8")
            if p == "/api/assets-manifest":
                manifest = {
                    f.relative_to(ui_dir).as_posix(): f.stat().st_mtime_ns
                    for f in ui_dir.rglob("*") if f.is_file()
                }
                return self._send(200, json.dumps(manifest).encode(), "application/json")
            if p.startswith("/ui/"):
                target = (ui_dir / p[len("/ui/"):]).resolve()
                if not str(target).startswith(str(ui_dir)):
                    return self._send(403, b"forbidden")
                if not target.is_file():
                    return self._send(404, b"not found")
                ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
                return self._send(200, target.read_bytes(), ctype)
            return self._send(404, b"not found")

    return Handler


def serve(tree, port: int = 8777) -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(Path(tree)))
    print(f"simulator: http://127.0.0.1:{port}/  (tree: {tree})")
    httpd.serve_forever()


if __name__ == "__main__":
    serve(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8777)
