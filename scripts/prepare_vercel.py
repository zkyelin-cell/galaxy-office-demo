#!/usr/bin/env python3
"""Build SQLite database and copy static assets for Vercel deployment."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))


def build_db() -> None:
    from storage import connect, get_db_path, init_schema, seed_if_empty

    csv_path = BASE / "工位台账_最终版.csv"
    if not csv_path.is_file():
        raise FileNotFoundError(f"缺少台账 CSV: {csv_path}")

    conn = connect()
    try:
        init_schema(conn)
        seed_if_empty(conn)
    finally:
        conn.close()

    db_path = get_db_path()
    if not db_path.is_file():
        raise FileNotFoundError(f"数据库未生成: {db_path}")
    size_kb = db_path.stat().st_size // 1024
    print(f"Database ready: {db_path} ({size_kb} KB)")


def copy_static() -> None:
    public = BASE / "public"
    if public.exists():
        shutil.rmtree(public)
    public.mkdir()
    shutil.copytree(BASE / "web" / "admin", public / "admin")
    shutil.copytree(BASE / "web" / "client", public / "book")
    (public / "index.html").write_text(
        '<!DOCTYPE html><html><head>'
        '<meta charset="utf-8">'
        '<meta http-equiv="refresh" content="0;url=/admin/">'
        '<title>银河大厦共享办公</title>'
        '</head><body></body></html>',
        encoding="utf-8",
    )
    print(f"Static assets copied to {public}")


if __name__ == "__main__":
    build_db()
    copy_static()
