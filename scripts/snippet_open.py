"""
snippet_open — ลดงานมือรอบ link snippet: สร้าง snippet ทั้งสัปดาห์ (A/B/-V) + pbcopy + เปิด Chrome หน้า affiliate

Usage: python3 scripts/snippet_open.py [--days 7] [--no-open]
ทำให้: offer_snippet.py --week -> pbcopy ไฟล์ -> open affiliate.shopee.co.th -> พิมพ์ขั้นถัดไป (Cmd+V ใน Console)
เตือนอายุ cookie ด้วย (ทำพร้อมรอบนี้ ถ้าใกล้หมดอายุ)
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AFFILIATE_URL = "https://affiliate.shopee.co.th/offer/product_offer"
_PBCOPY_RE = re.compile(r"^pbcopy < (.+)$", re.M)
COOKIE_SOON_DAYS = 4  # เตือนก่อน doctor WARN (5 วัน) หนึ่งวัน


def cookie_note(root: Path = ROOT, now: datetime | None = None) -> str | None:
    f = root / ".shopee_session.json"
    if not f.exists():
        return "cookie ไม่มี: python3 scripts/chrome_cookies.py"
    age = (now or datetime.now()) - datetime.fromtimestamp(f.stat().st_mtime)
    if age.days >= COOKIE_SOON_DAYS:
        return f"cookie อายุ {age.days} วัน ใกล้หมด: export ใหม่ด้วย python3 scripts/chrome_cookies.py (ทำพร้อมรอบนี้)"
    return None


def parse_snippet_path(stdout: str) -> Path | None:
    m = _PBCOPY_RE.search(stdout)
    return Path(m.group(1).strip()) if m else None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()
    r = subprocess.run([sys.executable, "scripts/offer_snippet.py", "--week", str(a.days)],
                       cwd=ROOT, capture_output=True, text=True)
    sys.stderr.write(r.stderr)
    if r.returncode != 0:
        return r.returncode
    path = parse_snippet_path(r.stdout)
    if path is None:
        print("ไม่มี pack ที่ต้องสร้าง/ต่ออายุ link — ไม่ต้อง paste")
        return 0
    path = path if path.is_absolute() else ROOT / path
    if sys.platform == "darwin":
        subprocess.run(["pbcopy"], input=path.read_bytes(), check=False)
        if not a.no_open:
            subprocess.run(["open", "-a", "Google Chrome", AFFILIATE_URL], check=False)
        print("snippet อยู่ใน clipboard แล้ว" + ("" if a.no_open else " + เปิด Chrome หน้า affiliate"))
    else:
        print(f"pbcopy < {path}")
    note = cookie_note()
    if note:
        print(f"! {note}")
    print("ขั้นต่อไป: Chrome > Cmd+Opt+J (Console) > Cmd+V > Enter แล้วรัน: python3 scripts/offer_apply.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
