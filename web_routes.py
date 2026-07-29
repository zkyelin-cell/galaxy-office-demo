"""Shared static page routing for local server and Vercel."""

from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def page_dir(name: str) -> Path:
    """Resolve admin/book asset directory (public/ on Vercel build, web/ locally)."""
    public_dir = BASE_DIR / "public" / name
    if public_dir.is_dir():
        return public_dir
    if name == "book":
        return BASE_DIR / "web" / "client"
    return BASE_DIR / "web" / name


def resolve_page(path: str) -> Path | None:
    """Map a URL path to a static file, or None if not a page route."""
    if path in {"/", "/admin", "/admin/"}:
        return page_dir("admin") / "index.html"
    if path.startswith("/admin/"):
        return page_dir("admin") / path.removeprefix("/admin/")
    if path in {"/book", "/book/"}:
        return page_dir("book") / "index.html"
    if path.startswith("/book/"):
        return page_dir("book") / path.removeprefix("/book/")
    return None
