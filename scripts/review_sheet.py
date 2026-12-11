"""
review_sheet — รวมรูปที่ gen เสร็จของทุก pack เป็นภาพเดียว (แถวละ pack) ให้ STP ตอบ "ผ่านหมด" หรือเลขแถวที่ไม่ผ่าน

Usage: python3 scripts/review_sheet.py [--out output/.handoff/review-<date>.png] [pack ...]
ไม่ใส่ pack = ทุก pack ใน ready-to-post ที่มีรูปครบ
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.overlay import _find_font
from scripts.prepare_assets import IMAGE_NAMES

TILE, PAD, LABEL = 300, 8, 44


def build_sheet(packs: list[Path], out: Path) -> Path:
    rows = [(i + 1, p) for i, p in enumerate(packs) if all((p / "generated" / n).exists() for n in IMAGE_NAMES)]
    if not rows:
        raise ValueError("ไม่มี pack ที่รูปครบ")
    cols = len(IMAGE_NAMES)
    w = cols * (TILE + PAD) + PAD
    h = len(rows) * (TILE + LABEL + PAD) + PAD
    img = Image.new("RGB", (w, h), (245, 245, 247))
    d = ImageDraw.Draw(img)
    font = _find_font(24)
    for r, (num, pack) in enumerate(rows):
        y = PAD + r * (TILE + LABEL + PAD)
        d.text((PAD, y + 8), f"{num}. {pack.name}", fill=(30, 30, 35), font=font)
        for c, name in enumerate(IMAGE_NAMES):
            t = Image.open(pack / "generated" / name).convert("RGB")
            t.thumbnail((TILE, TILE))
            img.paste(t, (PAD + c * (TILE + PAD), y + LABEL))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("packs", nargs="*")
    ap.add_argument("--out", default=f"output/.handoff/review-{date.today():%Y-%m-%d}.png")
    a = ap.parse_args()
    packs = [Path(p) for p in a.packs] or sorted(f.parent for f in Path("output/ready-to-post").glob("*/product.json"))
    print(build_sheet(packs, Path(a.out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
