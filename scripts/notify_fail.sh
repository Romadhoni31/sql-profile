#!/data/data/com.termux/files/usr/bin/sh
set -eu

PROJECT_DIR="/data/data/com.termux/files/home/projects/sql-profile"
REPORT_JSON="${1:-$PROJECT_DIR/reports/diff.json}"
LOG_FILE="$PROJECT_DIR/reports/notify.log"
SUMMARY="${DRIFT_NOTIFY_SUMMARY:-sql-profile schema drift detected}"

TS=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
printf '%s %s (report=%s)\n' "$TS" "$SUMMARY" "$REPORT_JSON" >> "$LOG_FILE"

if command -v termux-notification >/dev/null 2>&1; then
  termux-notification \
    --id "sql-profile-fail" \
    --title "sql-profile FAIL" \
    --content "$SUMMARY" >/dev/null 2>&1 || true
fi

if [ -n "${DRIFT_WEBHOOK_URL:-}" ] && command -v curl >/dev/null 2>&1; then
  PAYLOAD=$(printf '{"text":"%s","report":"%s"}' "$SUMMARY" "$REPORT_JSON")
  curl -fsS -m 10 -X POST -H "Content-Type: application/json" -d "$PAYLOAD" "$DRIFT_WEBHOOK_URL" >/dev/null 2>&1 || true
fi
