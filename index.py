"""Vercel entry — Flask serves pages and /api/*."""

from __future__ import annotations

from io import BytesIO

from flask import Flask, Request, Response, redirect, request, send_from_directory

from galaxy_api import GalaxyAPIHandler
from web_routes import page_dir

app = Flask(__name__)


class _HandlerBridge(GalaxyAPIHandler):
    def __init__(self, req: Request) -> None:
        self.headers = req.headers
        self.path = req.full_path if req.query_string else req.path
        self.rfile = BytesIO(req.get_data())
        self.wfile = BytesIO()
        self.response_status = 200
        self.response_headers: list[tuple[str, str]] = []

    def send_response(self, code: int, message: str | None = None) -> None:
        self.response_status = code

    def send_header(self, key: str, val: str) -> None:
        self.response_headers.append((key, val))

    def end_headers(self) -> None:
        return

    def send_error(self, code: int, message: str | None = None) -> None:
        self.response_status = code
        body = message or f"Error {code}"
        self.wfile.write(body.encode("utf-8"))

    def log_message(self, fmt: str, *args) -> None:
        print(fmt % args)

    def address_string(self) -> str:
        return request.remote_addr or "vercel"


def _dispatch(req: Request) -> Response:
    bridge = _HandlerBridge(req)
    if req.method == "GET":
        bridge.do_GET()
    elif req.method == "POST":
        bridge.do_POST()
    else:
        return Response("Method Not Allowed", status=405)

    headers = {key: val for key, val in bridge.response_headers}
    return Response(bridge.wfile.getvalue(), status=bridge.response_status, headers=headers)


@app.get("/")
def root() -> Response:
    return redirect("/admin/", code=302)


@app.get("/admin")
@app.get("/admin/")
@app.get("/admin/<path:filename>")
def admin_pages(filename: str = "index.html") -> Response:
    return send_from_directory(page_dir("admin"), filename)


@app.get("/book")
@app.get("/book/")
@app.get("/book/<path:filename>")
def book_pages(filename: str = "index.html") -> Response:
    return send_from_directory(page_dir("book"), filename)


@app.route("/api", methods=["GET", "POST"])
@app.route("/api/<path:_subpath>", methods=["GET", "POST"])
def api_handler(_subpath: str = "") -> Response:
    return _dispatch(request)
