from __future__ import annotations

import sqlite3
from pathlib import Path
from urllib.parse import quote


def connect_readonly(db_path: Path) -> sqlite3.Connection:
    resolved = db_path.expanduser().resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"Database tidak ditemukan: {resolved}")
    uri = f"file:{quote(str(resolved))}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def list_tables(conn: sqlite3.Connection, include_views: bool = False) -> list[dict[str, str]]:
    types = ("table", "view") if include_views else ("table",)
    placeholders = ",".join("?" for _ in types)
    rows = conn.execute(
        f"""
        SELECT name, type
        FROM sqlite_master
        WHERE type IN ({placeholders})
          AND name NOT LIKE 'sqlite_%'
        ORDER BY name
        """,
        types,
    ).fetchall()
    return [{"name": r["name"], "type": r["type"]} for r in rows]


def quote_ident(ident: str) -> str:
    return '"' + ident.replace('"', '""') + '"'
