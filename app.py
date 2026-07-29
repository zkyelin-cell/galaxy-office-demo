"""Galaxy Tower shared office demo server."""

from __future__ import annotations

import mimetypes
import os
from datetime import datetime
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from galaxy_api import GalaxyAPIHandler
from storage import connect, init_schema, seed_if_empty

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"
PORT = int(os.environ.get("PORT", "8000"))
HOST = os.environ.get("HOST", "0.0.0.0")


def serve_file(handler: GalaxyAPIHandler, path: Path) -> None:
    if not path.is_file():
        handler.send_error(404)
        return
    content = path.read_bytes()
    mime, _ = mimetypes.guess_type(str(path))
    handler.send_response(200)
    handler.send_header("Content-Type", mime or "application/octet-stream")
    handler.send_header("Content-Length", str(len(content)))
    handler.end_headers()
    handler.wfile.write(content)


class GalaxyHandler(GalaxyAPIHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path.startswith("/api/"):
            super().do_GET()
            return

        if path == "/book" or path.startswith("/book/"):
            rel = path.removeprefix("/book").lstrip("/") or "index.html"
            serve_file(self, WEB_DIR / "client" / rel)
            return

        if path == "/" or path.startswith("/admin/"):
            rel = path.removeprefix("/").removeprefix("admin/") or "index.html"
            serve_file(self, WEB_DIR / "admin" / rel)
            return

        self.send_error(404)


def main() -> None:
    init_schema(connect())
    seed_if_empty(connect())
    server = ThreadingHTTPServer((HOST, PORT), GalaxyHandler)
    print(f"Galaxy Tower demo running at http://{HOST}:{PORT}")
    print(f"Admin: http://{HOST}:{PORT}/")
    print(f"Client booking: http://{HOST}:{PORT}/book")
    server.serve_forever()


if __name__ == "__main__":
    main()
