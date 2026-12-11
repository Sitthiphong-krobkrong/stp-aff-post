"""
weekly_links — สร้าง snippet ลิงก์ของ pack 7 วันข้างหน้าครั้งเดียวต่อสัปดาห์ + ntfy ให้ STP paste (gen จะไม่ต้องรอ link/offer)

launchd อาทิตย์ 18:00 -> offer_snippet.py --week 7 -> ntfy พร้อมคำสั่ง copy-paste
STP: pbcopy < <ไฟล์> -> วางใน Console ของ affiliate.shopee.co.th -> python3 scripts/offer_apply.py

Usage: python3 scripts/weekly_links.py [--days 7] [--no-notify]
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build(days: int, runner=subprocess.run) -> str | None:
    """คืน path snippet (str) หรือ None ถ้าไม่มี pack ที่ต้องต่ออายุ"""
    proc = runner([sys.executable, "scripts/offer_snippet.py", "--week", str(days)], cwd=ROOT,
                  capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or "offer_snippet failed")[-300:])
    for line in (proc.stdout or "").splitlines():
        if line.startswith("pbcopy < "):
            return line.removeprefix("pbcopy < ").strip()
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--no-notify", action="store_true")
    args = ap.parse_args(argv)
    from scripts.notify import notify
    try:
        path = build(args.days)
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        if not args.no_notify:
            notify("STP Picks: สร้าง snippet ลิงก์ไม่ได้", str(exc)[:200], tags="warning")
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    if not path:
        print("ไม่มี pack ใน 7 วันที่ต้องสร้าง/ต่ออายุ link")
        return 0
    cmd = f"pbcopy < {path}"
    print(cmd)
    if not args.no_notify:
        notify("STP Picks: ลิงก์สัปดาห์นี้", f"วางครั้งเดียวจบ 7 วัน: {cmd} -> Console affiliate -> python3 scripts/offer_apply.py",
               tags="link")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
