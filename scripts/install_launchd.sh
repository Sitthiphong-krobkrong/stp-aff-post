#!/usr/bin/env bash
# ติดตั้ง launchd jobs ของ STP Picks จาก ops/launchd/*.plist
# - แทน __REPO__ / __PYTHON__ แล้วเขียนลง ~/Library/LaunchAgents (macOS บังคับ path นี้)
# - plist ต้องมี absolute path จึงใช้ไฟล์ที่ render แล้วแทน symlink; ต้นฉบับยังอยู่ใน repo
# - รันซ้ำได้: unload ตัวเดิมก่อนแล้ว load ใหม่
# Usage: scripts/install_launchd.sh [--dry-run] [--only com.stp.picks.mark-published]
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="${PYTHON:-$(command -v python3)}"
AGENTS_DIR="$HOME/Library/LaunchAgents"
DOMAIN="gui/$(id -u)"
DRY_RUN=0
ONLY_LABEL=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --only) ONLY_LABEL="${2:?--only ต้องมี label}"; shift 2 ;;
    *) echo "ERROR: option ไม่รู้จัก: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$PYTHON" ]]; then
  echo "ERROR: ไม่พบ python3 (ตั้ง PYTHON=/path/to/python3 ได้)" >&2
  exit 1
fi

mkdir -p "$REPO/output/logs"
[[ $DRY_RUN -eq 0 ]] && mkdir -p "$AGENTS_DIR"

FOUND=0
for src in "$REPO"/ops/launchd/*.plist; do
  label="$(basename "$src" .plist)"
  [[ -n "$ONLY_LABEL" && "$label" != "$ONLY_LABEL" ]] && continue
  FOUND=1
  dest="$AGENTS_DIR/$label.plist"
  rendered="$(sed -e "s|__REPO__|$REPO|g" -e "s|__PYTHON__|$PYTHON|g" -e "s|__HOME__|$HOME|g" "$src")"
  if [[ $DRY_RUN -eq 1 ]]; then
    echo "[dry-run] $label -> $dest"
    printf '%s\n' "$rendered" | plutil -lint - >/dev/null && echo "  plist OK"
    continue
  fi
  tmp="$AGENTS_DIR/.${label}.installing.plist"
  printf '%s\n' "$rendered" > "$tmp"
  plutil -lint "$tmp" >/dev/null
  mv "$tmp" "$dest"
  launchctl bootout "$DOMAIN/$label" 2>/dev/null || true
  launchctl bootstrap "$DOMAIN" "$dest"
  echo "installed: $label"
done
[[ -z "$ONLY_LABEL" || $FOUND -eq 1 ]] || { echo "ERROR: ไม่พบ $ONLY_LABEL" >&2; exit 2; }

if [[ $DRY_RUN -eq 0 ]]; then
  echo "logs: $REPO/output/logs/  |  ถอน: scripts/uninstall_launchd.sh"
fi
