from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


def iter_column_rows(profile: dict[str, Any]) -> list[dict[str, Any]]:
    db_path = profile.get("database", "")
    generated_at = profile.get("generated_at", "")
    rows: list[dict[str, Any]] = []

    for tbl in profile.get("tables") or []:
        table_name = tbl.get("table", "")
        row_count = int(tbl.get("row_count", 0))
        for col in tbl.get("columns") or []:
            top_vals = col.get("top_values") or []
            top_summary = "; ".join(
                f"{item.get('value')}:{item.get('count')}" for item in top_vals
            )
            rows.append(
                {
                    "generated_at": generated_at,
                    "database": db_path,
                    "table": table_name,
                    "table_rows": row_count,
                    "column": col.get("name", ""),
                    "declared_type": col.get("declared_type", ""),
                    "pk": int(col.get("pk", 0)),
                    "missing_count": int(col.get("missing_count", 0)),
                    "missing_rate": float(col.get("missing_rate", 0.0)),
                    "distinct_count": int(col.get("distinct_count", 0)),
                    "min": col.get("min"),
                    "max": col.get("max"),
                    "top_values": top_summary,
                }
            )
    return rows


def write_columns_csv(profile: dict[str, Any], out_path: Path) -> int:
    rows = iter_column_rows(profile)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "generated_at",
        "database",
        "table",
        "table_rows",
        "column",
        "declared_type",
        "pk",
        "missing_count",
        "missing_rate",
        "distinct_count",
        "min",
        "max",
        "top_values",
    ]
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)
    return len(rows)


def write_columns_jsonl(profile: dict[str, Any], out_path: Path) -> int:
    rows = iter_column_rows(profile)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return len(rows)
