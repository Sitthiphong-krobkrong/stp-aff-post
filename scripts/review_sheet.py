"""
review_sheet — รวมรูปที่ gen เสร็จของทุก pack เป็นภาพเดียว (แถวละ pack) ให้ STP ตอบ "ผ่านหมด" หรือเลขแถวที่ไม่ผ่าน

Usage: python3 scripts/review_sheet.py [--out output/.handoff/review-<date>.jpg] [--notify] [pack ...]
ไม่ใส่ pack = ทุก pack ใน ready-to-post ที่มีรูปครบ
--notify = ส่ง sheet เข้ามือถือผ่าน ntfy (scripts/notify.py) ให้ STP ตอบ ok หรือเลขแถวที่ต้องแก้
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.overlay import _find_font
from scripts.pack_layout import gen_dir, image_names

TILE, PAD, LABEL = 300, 8, 44


def _complete(pack: Path) -> bool:
    return all((gen_dir(pack) / n).exists() for n in image_names(pack))


def build_sheet(packs: list[Path], out: Path, *, annotated: bool = False, tile: int = TILE) -> Path:
    """annotated=True ใช้รูปที่มี callout แล้ว (annotated/) แทนรูปเปล่า"""
    rows = [(i + 1, p) for i, p in enumerate(packs) if _complete(p)]
    if not rows:
        raise ValueError("ไม่มี pack ที่รูปครบ")
    cols = max(len(image_names(p)) for _, p in rows)
    w = cols * (tile + PAD) + PAD
    h = len(rows) * (tile + LABEL + PAD) + PAD
    img = Image.new("RGB", (w, h), (245, 245, 247))
    d = ImageDraw.Draw(img)
    font = _find_font(24)
    for r, (num, pack) in enumerate(rows):
        y = PAD + r * (tile + LABEL + PAD)
        d.text((PAD, y + 8), f"{num}. {pack.name}", fill=(30, 30, 35), font=font)
        for c, name in enumerate(image_names(pack)):
            src = pack / "annotated" if annotated else gen_dir(pack)
            t = Image.open(src / name).convert("RGB")
            t.thumbnail((tile, tile))
            img.paste(t, (PAD + c * (tile + PAD), y + LABEL))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, quality=82) if out.suffix.lower() in (".jpg", ".jpeg") else img.save(out)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("packs", nargs="*")
    ap.add_argument("--out", default=f"output/.handoff/review-{date.today():%Y-%m-%d}.jpg")
    ap.add_argument("--notify", action="store_true", help="ส่ง sheet เข้ามือถือผ่าน ntfy (ไม่มี topic = macOS notification)")
    a = ap.parse_args()
    packs = [Path(p) for p in a.packs] or sorted(f.parent for f in Path("output/ready-to-post").glob("*/product.json"))
    out = build_sheet(packs, Path(a.out))
    print(out)
    if a.notify:
        from scripts.notify import notify
        n = sum(1 for p in packs if _complete(p))
        notify("STP Picks: รอ approve รูป", f"{n} pack — ตอบ ok หรือเลขแถวที่ต้องแก้ (แถวเรียงตามภาพ)",
               tags="frame_with_picture", image=out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
