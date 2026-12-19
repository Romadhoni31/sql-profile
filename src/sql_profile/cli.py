from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from .db import connect_readonly, list_tables
from .diff import compare_profiles, render_markdown
from .export import write_columns_csv, write_columns_jsonl
from .profiler import profile_database


def _parse_tables(raw: str | None) -> list[str] | None:
    if not raw:
        return None
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    return parts or None


def _resolve_notify_script() -> Path | None:
    project_root = Path(__file__).resolve().parents[2]
    candidates = [
        Path(os.environ["SQL_PROFILE_NOTIFY_SCRIPT"]) if os.environ.get("SQL_PROFILE_NOTIFY_SCRIPT") else None,
        project_root / "scripts" / "notify_fail.sh",
        Path.home() / "projects" / "csv-drift" / "scripts" / "notify_fail.sh",
    ]
    for c in candidates:
        if c and c.is_file() and os.access(c, os.X_OK):
            return c
    return None


def _trigger_fail_notify(report_path: Path | None, summary_text: str) -> None:
    script = _resolve_notify_script()
    if not script:
        return
    args = [str(script)]
    if report_path and report_path.is_file():
        args.append(str(report_path))
    env = os.environ.copy()
    env.setdefault("DRIFT_NOTIFY_SUMMARY", summary_text)
    subprocess.run(args, env=env, check=False)


def cmd_tables(args: argparse.Namespace) -> int:
    with connect_readonly(Path(args.db)) as conn:
        rows = list_tables(conn, include_views=args.include_views)
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for r in rows:
            print(f"{r['type']:5s}  {r['name']}")
    return 0


def cmd_snap(args: argparse.Namespace) -> int:
    data = profile_database(
        db_path=Path(args.db),
        tables=_parse_tables(args.tables),
        include_views=args.include_views,
        top_n=args.top_n,
    )
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    exported = []
    if args.export_csv:
        n_csv = write_columns_csv(data, Path(args.export_csv))
        exported.append(f"CSV={args.export_csv} ({n_csv} kolom)")
    if args.export_jsonl:
        n_jsonl = write_columns_jsonl(data, Path(args.export_jsonl))
        exported.append(f"JSONL={args.export_jsonl} ({n_jsonl} kolom)")

    extra = f" | export: {', '.join(exported)}" if exported else ""
    print(f"Snapshot tersimpan di {out} ({data['table_count']} tabel){extra}")
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    current = json.loads(Path(args.current).read_text(encoding="utf-8"))
    diff = compare_profiles(baseline, current)

    report_json_path: Path | None = None
    if args.report_json:
        report_json_path = Path(args.report_json)
        report_json_path.parent.mkdir(parents=True, exist_ok=True)
        payload = dict(diff)
        payload.setdefault("status", "FAIL" if (args.fail_on_schema_change and diff["has_schema_change"]) else "OK")
        payload.setdefault("exit_code", 2 if (args.fail_on_schema_change and diff["has_schema_change"]) else 0)
        payload.setdefault("file", diff.get("current_db") or "-")
        payload.setdefault("summary", {"findings_count": len(diff.get("added_tables") or []) + len(diff.get("removed_tables") or [])})
        report_json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    md = render_markdown(diff)
    if args.report_md:
        rm = Path(args.report_md)
        rm.parent.mkdir(parents=True, exist_ok=True)
        rm.write_text(md, encoding="utf-8")

    print(md)
    if args.fail_on_schema_change and diff["has_schema_change"]:
        if args.notify_on_fail:
            summary = f"sql-profile schema change: {diff.get('current_db')}"
            _trigger_fail_notify(report_json_path, summary)
        return 2
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sql-profile", description="SQLite schema & column profiler")
    sub = p.add_subparsers(dest="command", required=True)

    t = sub.add_parser("tables", help="Daftar tabel/view SQLite")
    t.add_argument("db", help="Path file SQLite")
    t.add_argument("--include-views", action="store_true")
    t.add_argument("--json", action="store_true")
    t.set_defaults(func=cmd_tables)

    s = sub.add_parser("snap", help="Buat snapshot profil SQLite ke JSON (+ export CSV/JSONL per kolom)")
    s.add_argument("db", help="Path file SQLite")
    s.add_argument("-o", "--output", required=True, help="Path output JSON")
    s.add_argument("--tables", help="Daftar tabel dipisah koma")
    s.add_argument("--include-views", action="store_true")
    s.add_argument("--top-n", type=int, default=5)
    s.add_argument("--export-csv", help="Export metrik per kolom ke CSV")
    s.add_argument("--export-jsonl", help="Export metrik per kolom ke JSONL")
    s.set_defaults(func=cmd_snap)

    c = sub.add_parser("compare", help="Bandingkan dua snapshot JSON")
    c.add_argument("--baseline", required=True)
    c.add_argument("--current", required=True)
    c.add_argument("--report-json")
    c.add_argument("--report-md")
    c.add_argument("--fail-on-schema-change", action="store_true")
    c.add_argument("--notify-on-fail", action="store_true", help="Panggil notify_fail.sh saat exit code 2")
    c.set_defaults(func=cmd_compare)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
