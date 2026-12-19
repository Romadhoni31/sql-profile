from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .db import connect_readonly, list_tables, quote_ident


def profile_table(conn: sqlite3.Connection, table: str, top_n: int = 5) -> dict[str, Any]:
    qt = quote_ident(table)
    row_count = conn.execute(f"SELECT COUNT(*) AS c FROM {qt}").fetchone()["c"]
    pragma_rows = conn.execute(f"PRAGMA table_info({qt})").fetchall()

    columns: list[dict[str, Any]] = []
    for col in pragma_rows:
        name = col["name"]
        ctype = (col["type"] or "TEXT").upper()
        qc = quote_ident(name)

        agg = conn.execute(
            f"""
            SELECT
                SUM(CASE WHEN {qc} IS NULL OR TRIM(CAST({qc} AS TEXT)) = '' THEN 1 ELSE 0 END) AS missing_cnt,
                COUNT(DISTINCT {qc}) AS distinct_cnt,
                MIN({qc}) AS min_val,
                MAX({qc}) AS max_val
            FROM {qt}
            """
        ).fetchone()

        missing_cnt = int(agg["missing_cnt"] or 0)
        missing_rate = round(missing_cnt / row_count, 6) if row_count else 0.0

        top_rows = conn.execute(
            f"""
            SELECT CAST({qc} AS TEXT) AS val, COUNT(*) AS cnt
            FROM {qt}
            GROUP BY {qc}
            ORDER BY cnt DESC, val ASC
            LIMIT ?
            """,
            (top_n,),
        ).fetchall()

        columns.append(
            {
                "name": name,
                "declared_type": ctype,
                "pk": int(col["pk"] or 0),
                "missing_count": missing_cnt,
                "missing_rate": missing_rate,
                "distinct_count": int(agg["distinct_cnt"] or 0),
                "min": agg["min_val"],
                "max": agg["max_val"],
                "top_values": [{"value": r["val"], "count": int(r["cnt"])} for r in top_rows],
            }
        )

    return {
        "table": table,
        "row_count": int(row_count),
        "column_count": len(columns),
        "columns": columns,
    }


def profile_database(
    db_path: Path,
    tables: list[str] | None = None,
    include_views: bool = False,
    top_n: int = 5,
) -> dict[str, Any]:
    resolved = db_path.expanduser().resolve()
    with connect_readonly(resolved) as conn:
        available = [t["name"] for t in list_tables(conn, include_views=include_views)]
        selected = tables if tables else available
        missing = [t for t in selected if t not in available]
        if missing:
            raise ValueError(f"Tabel tidak ditemukan: {', '.join(missing)}")

        profiles = [profile_table(conn, t, top_n=top_n) for t in selected]

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "database": str(resolved),
        "table_count": len(profiles),
        "tables": profiles,
    }
