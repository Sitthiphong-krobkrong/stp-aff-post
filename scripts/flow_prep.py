"""
flow_prep — เตรียมของให้ Google Flow ล่วงหน้า: รูป 4 ใบไม่มีตัวหนัง (generated/) + prompt.txt ลง ~/Desktop/stp-picks/<pack>/

Usage: python3 scripts/flow_prep.py [pack ...] [--days 7]
ไม่ใส่ pack = pack ที่ video_recommended (vss) ภายใน --days วัน; template ล้วน 0 AI tokens
STP เหลือแค่ลากรูปเข้า Flow + วาง prompt + กด generate (Flow ไม่มี API)
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.pack_layout import gen_dir, image_names
from scripts.video_flow import master_prompt

OUT_DIR = Path.home() / "Desktop" / "stp-picks"


def candidate_packs(root: Path = Path("output"), days: int = 7, today: date | None = None) -> list[Path]:
    lo = today or date.today()
    hi = lo + timedelta(days=days)
    out = []
    for d in sorted(p.parent for sub in ("ready-to-post", "scheduled") for p in (root / sub).glob("*/product.json")):
        j = json.loads((d / "product.json").read_text(encoding="utf-8"))
        td = j.get("target_post_date")
        if j.get("video_recommended") and td and lo <= date.fromisoformat(td) <= hi:
            out.append(d)
    return out


def prep(pack: Path, out_dir: Path = OUT_DIR) -> Path | None:
    imgs = [gen_dir(pack) / n for n in image_names(pack)]
    if not all(i.exists() for i in imgs):
        return None
    dest = out_dir / pack.name
    dest.mkdir(parents=True, exist_ok=True)
    for i in imgs:
        shutil.copy2(i, dest / i.name)
    (dest / "prompt.txt").write_text(master_prompt(), encoding="utf-8")
    return dest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("packs", nargs="*")
    ap.add_argument("--days", type=int, default=7)
    a = ap.parse_args()
    packs = [Path(p) for p in a.packs] or candidate_packs(days=a.days)
    if not packs:
        print("ไม่มี pack ที่ video_recommended (รัน pipeline.py video-pick --date D ก่อน)")
        return 0
    for p in packs:
        dest = prep(p)
        print(f"{p.name}: {dest}" if dest else f"{p.name}: รูป generated ไม่ครบ ข้าม")
    print("ต่อไป: ลากรูป 4 ใบเข้า Flow (9:16) + วาง prompt.txt + กด generate แล้วลากคลิปลง ~/Desktop/Personal/video-aff")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
