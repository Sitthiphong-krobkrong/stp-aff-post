#!/usr/bin/env bash
# ติดตั้ง launchd jobs ของ STP Picks จาก ops/launchd/*.plist
# - แทน __REPO__ / __PYTHON__ แล้วเขียนลง ~/Library/LaunchAgents (macOS บังคับ path นี้)
# - plist ต้องมี absolute path จึงใช้ไฟล์ที่ render แล้วแทน symlink; ต้นฉบับยังอยู่ใน repo
# - รันซ้ำได้: unload ตัวเดิมก่อนแล้ว load ใหม่
# Usage: scripts/install_launchd.sh [--dry-run] [label...]   # ระบุ label = ติดตั้งเฉพาะตัวนั้น
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="${PYTHON:-$(command -v python3)}"
AGENTS_DIR="$HOME/Library/LaunchAgents"
DOMAIN="gui/$(id -u)"
DRY_RUN=0
if [[ "${1:-}" == "--dry-run" ]]; then DRY_RUN=1; shift; fi
ONLY=" $* "
for label in "$@"; do
  [[ -f "$REPO/ops/launchd/$label.plist" ]] || { echo "ERROR: ไม่มี job ชื่อ $label" >&2; exit 1; }
done

if [[ -z "$PYTHON" ]]; then
  echo "ERROR: ไม่พบ python3 (ตั้ง PYTHON=/path/to/python3 ได้)" >&2
  exit 1
fi

mkdir -p "$REPO/output/logs"
[[ $DRY_RUN -eq 0 ]] && mkdir -p "$AGENTS_DIR"

for src in "$REPO"/ops/launchd/*.plist; do
  label="$(basename "$src" .plist)"
  [[ "$ONLY" == "  " || "$ONLY" == *" $label "* ]] || continue
  dest="$AGENTS_DIR/$label.plist"
  rendered="$(sed -e "s|__REPO__|$REPO|g" -e "s|__PYTHON__|$PYTHON|g" -e "s|__HOME__|$HOME|g" "$src")"
  if [[ $DRY_RUN -eq 1 ]]; then
    echo "[dry-run] $label -> $dest"
    printf '%s\n' "$rendered" | plutil -lint - >/dev/null && echo "  plist OK"
    continue
  fi
  launchctl bootout "$DOMAIN/$label" 2>/dev/null || true
  printf '%s\n' "$rendered" > "$dest"
  plutil -lint "$dest" >/dev/null
  launchctl bootstrap "$DOMAIN" "$dest"
  echo "installed: $label"
done

[[ $DRY_RUN -eq 0 ]] && echo "logs: $REPO/output/logs/  |  ถอน: scripts/uninstall_launchd.sh"
