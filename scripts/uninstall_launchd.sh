#!/usr/bin/env bash
# ถอน launchd jobs ของ STP Picks (เฉพาะ label ที่อยู่ใน ops/launchd/)
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
AGENTS_DIR="$HOME/Library/LaunchAgents"
DOMAIN="gui/$(id -u)"

for src in "$REPO"/ops/launchd/*.plist; do
  label="$(basename "$src" .plist)"
  launchctl bootout "$DOMAIN/$label" 2>/dev/null || true
  rm -f "$AGENTS_DIR/$label.plist"
  echo "removed: $label"
done
