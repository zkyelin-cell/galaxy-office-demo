"""Galaxy Tower shared office demo — local development server."""

from __future__ import annotations

import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from galaxy_api import GalaxyAPIHandler
from storage import connect, init_schema, seed_if_empty
from web_routes import resolve_page

PORT = int(os.environ.get("PORT", "8000"))
HOST = os.environ.get("HOST", "127.0.0.1")


def serve_file(handler: BaseHTTPRequestHandler, path: Path) -> None:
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
        from urllib.parse import urlparse

        path = urlparse(self.path).path

        if path.startswith("/api/"):
            super().do_GET()
            return

        page = resolve_page(path)
        if page:
            serve_file(self, page)
            return

        self.send_error(404)


def main() -> None:
    init_schema(connect())
    seed_if_empty(connect())
    server = ThreadingHTTPServer((HOST, PORT), GalaxyHandler)
    print("银河大厦共享办公 Demo 已启动")
    print(f"  管理台:   http://127.0.0.1:{PORT}/")
    print(f"  扫码预约: http://127.0.0.1:{PORT}/book")
    print("按 Ctrl+C 停止")
    server.serve_forever()


if __name__ == "__main__":
    main()
