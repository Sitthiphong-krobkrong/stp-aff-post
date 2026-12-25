"""
room_check — เทียบรูป 4 ใบของ pack กับ room plate + กันเอง แล้ว flag ใบที่ฉากหลุด (0 AI tokens)

วัดแบบเบาด้วย Pillow:
- colour histogram (RGB 4x4x4 บน thumbnail 64px) -> histogram intersection 0..1
- warmth (mean R - mean B) -> สี/อุณหภูมิแสงต่างจากใบอื่น
ผลเป็น warning ให้ AI ตรวจด้วยตาอีกรอบ (ไม่ใช่ตัวตัดสินสุดท้าย); threshold ปรับได้ที่ THRESHOLDS

Usage:
    python3 scripts/pipeline.py room-check --package <dir> [<dir> ...]
"""

from __future__ import annotations

import re
from pathlib import Path
from statistics import median

from PIL import Image

from scripts.pack_layout import LEGACY_IMAGE_NAMES, gen_dir, image_names

IMAGE_NAMES = LEGACY_IMAGE_NAMES  # legacy; ใช้ image_names(pkg) เมื่อมี pack
PLATE_EXEMPT = {"02-close-up.png"}  # close-up เห็นฉากน้อย ไม่เทียบกับ plate
THRESHOLDS = {
    "set_min": 0.45,        # ค่าเฉลี่ย similarity กับอีก 3 ใบ ต่ำกว่านี้ = ฉากหลุด
    "set_gap": 0.12,        # ต่ำกว่า similarity ของอีก 3 ใบกันเองเกินนี้ = outlier (ชุดจริง 12 Dec gap <= 0.08)
    "plate_min": 0.40,      # hero/wide/context vs plate
    "warmth_gap": 20.0,     # mean(R-B) ต่างจาก median ของชุดเกินนี้ = แสง/สีผิด
}
_BINS = 4
_PLATE_RE = re.compile(r"^\*\*room_plate:\*\* (\S+\.png)\s*$", re.MULTILINE)


def features(path: Path) -> dict:
    with Image.open(path) as im:
        small = im.convert("RGB").resize((64, 64))
    raw = small.tobytes()
    pixels = [tuple(raw[i:i + 3]) for i in range(0, len(raw), 3)]
    hist = [0.0] * (_BINS ** 3)
    step = 256 // _BINS
    for r, g, b in pixels:
        hist[(r // step) * _BINS * _BINS + (g // step) * _BINS + (b // step)] += 1
    n = float(len(pixels))
    return {
        "hist": [h / n for h in hist],
        "warmth": sum(p[0] - p[2] for p in pixels) / n,
    }


def similarity(a: dict, b: dict) -> float:
    """histogram intersection 0..1 (1 = สีเหมือนกันทั้งภาพ)"""
    return round(sum(min(x, y) for x, y in zip(a["hist"], b["hist"])), 3)


def check_images(images: dict[str, Path], plate: Path | None = None, th: dict | None = None) -> dict:
    """images: {name: path} (4 ใบ) -> {"per_image": {...}, "flags": [...]}"""
    th = {**THRESHOLDS, **(th or {})}
    feats = {name: features(p) for name, p in images.items()}
    plate_f = features(plate) if plate else None
    names = list(feats)
    set_sim = {n: round(sum(similarity(feats[n], feats[o]) for o in names if o != n) / max(1, len(names) - 1), 3)
               for n in names}
    med_sim = median(set_sim.values())

    def peers_sim(n: str) -> float:
        """similarity เฉลี่ยระหว่างอีก 3 ใบกันเอง (leave-one-out) — baseline ของชุดถ้าไม่มีใบ n"""
        others = [o for o in names if o != n]
        pairs = [similarity(feats[x], feats[y]) for i, x in enumerate(others) for y in others[i + 1:]]
        return sum(pairs) / len(pairs) if pairs else set_sim[n]
    med_warm = median(f["warmth"] for f in feats.values())
    per_image, flags = {}, []
    for n in names:
        row = {"set_sim": set_sim[n], "warmth": round(feats[n]["warmth"], 1)}
        baseline = peers_sim(n)
        if set_sim[n] < th["set_min"] or baseline - set_sim[n] > th["set_gap"]:
            flags.append(f"{n}: สี/ฉากต่างจากอีก 3 ใบ (sim {set_sim[n]} vs อีก 3 ใบกันเอง {round(baseline, 3)})")
        if abs(feats[n]["warmth"] - med_warm) > th["warmth_gap"]:
            flags.append(f"{n}: อุณหภูมิแสง/สีต่างจากชุด (warmth {row['warmth']} vs median {round(med_warm, 1)})")
        if plate_f is not None and n not in PLATE_EXEMPT:
            row["plate_sim"] = similarity(feats[n], plate_f)
            if row["plate_sim"] < th["plate_min"]:
                flags.append(f"{n}: ไม่เหมือน room plate (sim {row['plate_sim']} < {th['plate_min']})")
        per_image[n] = row
    return {"per_image": per_image, "flags": flags}


def check_package(pkg: Path, root: Path | None = None) -> dict:
    """อ่าน generated/ 4 ใบ + plate จาก header image-generation.md"""
    root = root or Path(__file__).resolve().parent.parent
    gen = gen_dir(pkg)
    names = image_names(pkg)
    missing = [n for n in names if not (gen / n).is_file()]
    if missing:
        return {"ok": False, "error": f"ไม่ครบ 4 รูป: {missing}", "flags": []}
    md = pkg / "image-generation.md"
    m = _PLATE_RE.search(md.read_text(encoding="utf-8")) if md.exists() else None
    plate = root / m.group(1) if m and (root / m.group(1)).is_file() else None
    res = check_images({n: gen / n for n in names}, plate)
    res.update(ok=not res["flags"], plate=str(plate) if plate else None)
    return res
