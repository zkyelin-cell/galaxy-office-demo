"""Vercel serverless entry — serves static pages and API."""

from __future__ import annotations

import mimetypes
from pathlib import Path
from urllib.parse import urlparse

from galaxy_api import GalaxyAPIHandler

BASE_DIR = Path(__file__).resolve().parent.parent
PUBLIC_DIR = BASE_DIR / "public"


def _serve_file(handler: GalaxyAPIHandler, path: Path) -> None:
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


class handler(GalaxyAPIHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path.startswith("/api/"):
            super().do_GET()
            return

        if not PUBLIC_DIR.is_dir():
            self.send_error(503, "Static assets missing; run scripts/prepare_vercel.py")
            return

        if path in {"/", "/admin", "/admin/"}:
            _serve_file(self, PUBLIC_DIR / "admin" / "index.html")
            return
        if path in {"/book", "/book/"}:
            _serve_file(self, PUBLIC_DIR / "book" / "index.html")
            return
        if path.startswith("/admin/"):
            _serve_file(self, PUBLIC_DIR / "admin" / path.removeprefix("/admin/"))
            return
        if path.startswith("/book/"):
            _serve_file(self, PUBLIC_DIR / "book" / path.removeprefix("/book/"))
            return

        self.send_error(404)
