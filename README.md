# sql-profile Profiler Database Lokal Cepat

CLI ringan berbasis Python standard library + SQLite read-only untuk profiling skema/kolom, export metrik per kolom (CSV/JSONL), dan perbandingan snapshot dengan hook notifikasi gagal di Termux.

## Subcommand
- `tables <db>` — daftar tabel/view SQLite.
- `snap <db> -o <snapshot.json>` — snapshot profil + opsional `--export-csv` dan `--export-jsonl` per kolom.
- `compare --baseline <a.json> --current <b.json>` — diff skema & baris, `--fail-on-schema-change` (exit code `2`), dan `--notify-on-fail`.

## Contoh Penggunaan
```bash
PYTHONPATH=src python -m sql_profile.cli snap tests/sample.db \
  -o snapshots/base.json \
  --export-csv reports/columns.csv \
  --export-jsonl reports/columns.jsonl

PYTHONPATH=src python -m sql_profile.cli compare \
  --baseline snapshots/base.json \
  --current snapshots/next.json \
  --report-json reports/diff.json \
  --report-md reports/diff.md \
  --fail-on-schema-change \
  --notify-on-fail
