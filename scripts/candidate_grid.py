"""
candidate_grid — ภาพ grid ผู้สมัครสินค้า (รูป ชื่อ ราคา ยอดขาย rating คอม ฿) ให้ STP ตอบเป็นเลขได้เลย

Usage: python3 scripts/candidate_grid.py output/.handoff/shortlist-<date>.json [out.png]
เลขในภาพ = ลำดับ primaries ก่อน แล้วตามด้วย spares (ใช้ตอบ "เอา 1,3")
ไม่ต้องมี network ครบ: โหลดรูปไม่ได้จะวาด placeholder แทน
"""

from __future__ import annotations

import io
import json
import re
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.overlay import _find_font

CARD_W, IMG_H, TEXT_H, COLS, PAD = 360, 360, 150, 4, 12
BG, CARD, INK, MUTED, BADGE = (245, 245, 247), (255, 255, 255), (30, 30, 35), (110, 110, 120), (238, 77, 45)


def fetch_image(url: str, timeout: int = 8) -> Image.Image | None:
    if not url.startswith("https://"):
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - https only
            return Image.open(io.BytesIO(r.read(5_000_000))).convert("RGB")
    except Exception:  # noqa: BLE001
        return None


def _price_low(price_range: str) -> float:
    m = re.search(r"[\d.]+", (price_range or "").replace(",", ""))
    return float(m.group()) if m else 0.0


def card_lines(e: dict) -> list[str]:
    low, rate = _price_low(e.get("price_range", "")), e.get("commission_rate") or 0
    sales, rating = e.get("sales_count"), e.get("rating")
    return [
        str(e.get("name", ""))[:34],
        f"{e.get('price_range') or '-'}   ขาย {sales:,}" if sales else f"{e.get('price_range') or '-'}",
        f"rating {rating:g}   คอม {rate:g}% (~฿{low * rate / 100:.0f})" if rating else f"คอม {rate:g}% (~฿{low * rate / 100:.0f})",
        f"{e.get('product_type') or ''}",
    ]


def merge_batch(days: list[tuple[str, dict]]) -> dict:
    """รวม shortlist หลายวันเป็นชุดเดียว: primaries ทุกวัน (ติดป้าย วัน+ช่อง 12:00/21:00) ก่อน แล้วค่อย spares
    เลขในภาพ = เลขที่ STP ตอบครั้งเดียว; _slot บอกช่องที่เสนอ (spare = ไม่มีช่อง ใช้แทนตัวที่ตก)"""
    slots = ("12:00", "21:00")
    pri, spare = [], []
    for d, data in days:
        for i, e in enumerate(data.get("primaries", [])):
            pri.append({**e, "_slot": f"{d[5:]} {slots[i % 2]}", "_date": d})
        for e in data.get("spares", []):
            spare.append({**e, "_slot": f"สำรอง {d[5:]}", "_date": d})
    return {"primaries": pri, "spares": spare}


def build_grid(data: dict, out: Path, title: str = "", fetch=fetch_image) -> Path:
    entries = list(data.get("primaries", [])) + list(data.get("spares", []))
    if not entries:
        raise ValueError("shortlist ว่าง")
    rows = (len(entries) + COLS - 1) // COLS
    head = 56
    cw, ch = CARD_W, IMG_H + TEXT_H
    img = Image.new("RGB", (COLS * (cw + PAD) + PAD, head + rows * (ch + PAD) + PAD), BG)
    d = ImageDraw.Draw(img)
    f_s, f_m, f_b = _find_font(20), _find_font(24), _find_font(34)
    n_pri = len(data.get("primaries", []))
    d.text((PAD, 12), f"{title}  เลือกเลข (1-{n_pri} = ตัวหลัก, ที่เหลือ = สำรอง)", fill=INK, font=f_m)
    for i, e in enumerate(entries):
        x, y = PAD + (i % COLS) * (cw + PAD), head + PAD + (i // COLS) * (ch + PAD)
        d.rounded_rectangle([x, y, x + cw, y + ch], radius=12, fill=CARD)
        pic = fetch(e.get("image_url", "")) if e.get("image_url") else None
        if pic:
            pic.thumbnail((cw, IMG_H))
            img.paste(pic, (x + (cw - pic.width) // 2, y + (IMG_H - pic.height) // 2))
        else:
            d.text((x + 20, y + IMG_H // 2), "no image", fill=MUTED, font=f_m)
        d.ellipse([x + 8, y + 8, x + 56, y + 56], fill=BADGE if i < n_pri else MUTED)
        d.text((x + 32, y + 32), str(i + 1), fill=(255, 255, 255), font=f_b, anchor="mm")
        if e.get("_slot"):
            d.rounded_rectangle([x + cw - 150, y + 8, x + cw - 8, y + 40], radius=8, fill=(30, 30, 35))
            d.text((x + cw - 79, y + 24), e["_slot"], fill=(255, 255, 255), font=f_s, anchor="mm")
        for j, line in enumerate(card_lines(e)):
            d.text((x + 10, y + IMG_H + 8 + j * 32), line, fill=INK if j < 3 else MUTED, font=f_s)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def main() -> int:
    src = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_suffix(".png")
    print(build_grid(json.loads(src.read_text(encoding="utf-8")), out, title=src.stem))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
