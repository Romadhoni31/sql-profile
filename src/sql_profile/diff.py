from __future__ import annotations

from typing import Any


def _index_tables(profile: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {t["table"]: t for t in (profile.get("tables") or [])}


def compare_profiles(baseline: dict[str, Any], current: dict[str, Any]) -> dict[str, Any]:
    base_tables = _index_tables(baseline)
    curr_tables = _index_tables(current)

    added_tables = sorted(set(curr_tables) - set(base_tables))
    removed_tables = sorted(set(base_tables) - set(curr_tables))
    common_tables = sorted(set(base_tables) & set(curr_tables))

    table_diffs: list[dict[str, Any]] = []
    for name in common_tables:
        b = base_tables[name]
        c = curr_tables[name]
        b_cols = {col["name"]: col for col in (b.get("columns") or [])}
        c_cols = {col["name"]: col for col in (c.get("columns") or [])}

        added_cols = sorted(set(c_cols) - set(b_cols))
        removed_cols = sorted(set(b_cols) - set(c_cols))

        col_changes: list[dict[str, Any]] = []
        for col_name in sorted(set(b_cols) & set(c_cols)):
            bc = b_cols[col_name]
            cc = c_cols[col_name]
            missing_delta = round(float(cc["missing_rate"]) - float(bc["missing_rate"]), 6)
            type_changed = bc["declared_type"] != cc["declared_type"]
            if type_changed or abs(missing_delta) >= 0.05:
                col_changes.append(
                    {
                        "column": col_name,
                        "type_before": bc["declared_type"],
                        "type_after": cc["declared_type"],
                        "missing_rate_before": bc["missing_rate"],
                        "missing_rate_after": cc["missing_rate"],
                        "missing_rate_delta": missing_delta,
                    }
                )

        row_before = int(b.get("row_count", 0))
        row_after = int(c.get("row_count", 0))
        row_delta = row_after - row_before
        row_delta_pct = round((row_delta / row_before) * 100, 2) if row_before else None

        table_diffs.append(
            {
                "table": name,
                "rows_before": row_before,
                "rows_after": row_after,
                "rows_delta": row_delta,
                "rows_delta_pct": row_delta_pct,
                "added_columns": added_cols,
                "removed_columns": removed_cols,
                "column_changes": col_changes,
            }
        )

    has_schema_change = bool(added_tables or removed_tables) or any(
        td["added_columns"] or td["removed_columns"] or any(ch["type_before"] != ch["type_after"] for ch in td["column_changes"])
        for td in table_diffs
    )

    return {
        "baseline_db": baseline.get("database"),
        "current_db": current.get("database"),
        "has_schema_change": has_schema_change,
        "added_tables": added_tables,
        "removed_tables": removed_tables,
        "tables": table_diffs,
    }


def render_markdown(diff: dict[str, Any]) -> str:
    lines = [
        "# SQL Profile Diff",
        f"- Baseline: `{diff.get('baseline_db')}`",
        f"- Current: `{diff.get('current_db')}`",
        f"- Schema changed: **{'YES' if diff.get('has_schema_change') else 'NO'}**",
        f"- Added tables: `{', '.join(diff.get('added_tables') or []) or '-'}`",
        f"- Removed tables: `{', '.join(diff.get('removed_tables') or []) or '-'}`",
        "",
    ]
    for td in diff.get("tables") or []:
        pct = f"{td['rows_delta_pct']:+.2f}%" if td["rows_delta_pct"] is not None else "n/a"
        lines.append(f"## `{td['table']}`")
        lines.append(f"- Rows: {td['rows_before']} -> {td['rows_after']} ({td['rows_delta']:+d}, {pct})")
        if td["added_columns"]:
            lines.append(f"- Added columns: `{', '.join(td['added_columns'])}`")
        if td["removed_columns"]:
            lines.append(f"- Removed columns: `{', '.join(td['removed_columns'])}`")
        for ch in td["column_changes"]:
            lines.append(
                f"- `{ch['column']}`: type `{ch['type_before']}` -> `{ch['type_after']}`, "
                f"missing `{ch['missing_rate_before']:.2%}` -> `{ch['missing_rate_after']:.2%}`"
            )
        lines.append("")
    return "\n".join(lines).strip() + "\n"
