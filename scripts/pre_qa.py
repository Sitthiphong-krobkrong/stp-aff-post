"""
pre_qa — script ตรวจรูป 4 ใบก่อน Claude visual QA (0 AI tokens)

ตรวจด้วย Pillow:
- size / ภาพเปล่า / exposure ผิดปกติ
- near-duplicate ระหว่างใบ (dHash)
- composition ของ hero + close-up: product อยู่กลางภาพ ไม่ชิดขอบ (edge-energy centroid + border ring)
- room-check เดิม (ฉาก/สี/แสงหลุด)

ข้อจำกัด: ตรวจโลโก้แบรนด์ด้วย script ไม่ได้ (ไม่มี ML) -> ปล่อยให้ Claude visual QA ดู combined-preview
ใบที่ติด flag = gen ใหม่เอง ไม่ต้องเสีย token ให้ Claude ดูรูปที่พังชัด ๆ

Usage:
    python3 scripts/pre_qa.py --package <dir> [<dir> ...]    # exit 1 ถ้ามี flag; เขียน pre-qa.json ใน pack
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageFilter, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.pack_layout import LEGACY_IMAGE_NAMES, gen_dir, image_names
from scripts.qa_assemble import _dhash, _hamming_distance

IMAGE_NAMES = LEGACY_IMAGE_NAMES  # legacy; ใช้ image_names(pkg) เมื่อมี pack
COMPOSITION_CHECKED = ("01-hero.png", "02-close-up.png")  # wide/context ไม่ต้องอยู่กลาง
TH = {
    "min_side": 512,
    "min_std": 14.0,        # luminance std ต่ำกว่านี้ = ภาพเกือบเปล่า
    "mean_lo": 35.0,
    "mean_hi": 225.0,
    "dup_bits": 5,          # dHash hamming <= นี้ = ซ้ำกันเกินไป
    "center_offset": 0.20,  # edge centroid ห่างจากกลางภาพ เกินนี้ = ไม่อยู่กลาง (pack ที่ approve แล้ว 27 รูป max 0.13)
    "border_share": 0.40,   # edge energy ในวงขอบนอก 8% เกินนี้ = ของชิด/ล้นขอบ (approved max 0.27)
}
_GRID = 96
_RING = 0.08


def composition_stats(img: Image.Image) -> dict:
    """edge-energy centroid (offset จากกลาง 0..~0.7) + สัดส่วน edge energy ที่วงขอบ"""
    g = img.convert("L").resize((_GRID, _GRID)).filter(ImageFilter.GaussianBlur(1)).filter(ImageFilter.FIND_EDGES)
    px = g.tobytes()
    total = 0
    for i, v in enumerate(px):
        y, x = divmod(i, _GRID)
        if 2 <= x < _GRID - 2 and 2 <= y < _GRID - 2:
            total += v
    total = total or 1
    cx = cy = ring = 0.0
    edge = int(_GRID * _RING)
    for i, v in enumerate(px):
        if not v:
            continue
        y, x = divmod(i, _GRID)
        if x < 2 or y < 2 or x >= _GRID - 2 or y >= _GRID - 2:
            continue  # FIND_EDGES สร้าง edge ปลอมที่ขอบภาพ
        cx += v * x
        cy += v * y
        if x < edge or x >= _GRID - edge or y < edge or y >= _GRID - edge:
            ring += v
    cx, cy = cx / total / _GRID, cy / total / _GRID
    return {"offset": round(((cx - 0.5) ** 2 + (cy - 0.5) ** 2) ** 0.5, 3), "border_share": round(ring / total, 3)}


def _ring_edges(path: Path) -> list[float]:
    """edge map 64x64 เฉพาะวงนอก (ตัดกลางภาพ 50% ที่สินค้าเปลี่ยนได้) ใช้เทียบโครงฉาก"""
    n = 64
    with Image.open(path) as im:
        g = im.convert("L").resize((n, n)).filter(ImageFilter.GaussianBlur(1.5))
    px = list(g.getdata())
    out = []
    for y in range(n - 1):
        for x in range(n - 1):
            if n // 4 <= x < 3 * n // 4 and n // 4 <= y < 3 * n // 4:
                continue
            out.append(abs(px[y * n + x + 1] - px[y * n + x]) + abs(px[(y + 1) * n + x] - px[y * n + x]))
    mean = sum(out) / len(out)
    return [v - mean for v in out]


def scene_similarity(a: Path, b: Path) -> float:
    """correlation ของโครงวงนอก -1..1 (สูง = กล้อง/ฉากเดียวกัน); ใช้จับกล้อง/ scale เพี้ยนระหว่างใบ 1 กับใบ 4"""
    ea, eb = _ring_edges(a), _ring_edges(b)
    den = (sum(v * v for v in ea) * sum(v * v for v in eb)) ** 0.5
    return sum(x * y for x, y in zip(ea, eb)) / den if den else 0.0


def check_scene_lock(images: dict[str, Path], th: dict | None = None) -> tuple[list[dict], list[dict]]:
    """ba-v1: ใบ 1-problem vs 4-result ต้องกล้องเดียวกัน; คืน (flags, warnings)
    calibrate จาก pack จริง: ผ่านปกติ 0.57-0.99, roller-blind ที่กล้องเพี้ยน 0.03, ม่านกันแสงที่เปลี่ยนใหญ่แต่ OK 0.29"""
    th = {"drift_fail": 0.20, "drift_warn": 0.40, **(th or {})}
    a, b = images.get("1-problem.png"), images.get("4-result.png")
    if not (a and b):
        return [], []
    sim = scene_similarity(a, b)
    detail = f"1-problem vs 4-result ring corr {sim:.2f}"
    if sim < th["drift_fail"]:
        return [{"image": "4-result.png", "code": "scene_drift", "detail": detail}], []
    if sim < th["drift_warn"]:
        return [], [{"image": "4-result.png", "code": "scene_drift_warn", "detail": detail + " (ดูด้วยตา: กล้อง/สัดส่วนต้องเท่าเดิม)"}]
    return [], []


def changed_region(a: Path, b: Path, n: int = 96, thr: int = 40) -> dict:
    """ส่วนที่ b ต่างจาก a (edit จากใบ 1): bbox normalized 0..1 + สัดส่วนพื้นที่ที่เปลี่ยน + พิกเซลที่เปลี่ยนเป็น list (x, y) normalized"""
    with Image.open(a) as ia, Image.open(b) as ib:
        ga = ia.convert("L").resize((n, n)).filter(ImageFilter.GaussianBlur(1.0))
        gb = ib.convert("L").resize((n, n)).filter(ImageFilter.GaussianBlur(1.0))
    pa, pb = list(ga.getdata()), list(gb.getdata())
    pts = [((i % n + 0.5) / n, (i // n + 0.5) / n) for i in range(n * n) if abs(pa[i] - pb[i]) > thr]
    if not pts:
        return {"bbox": None, "share": 0.0, "points": []}
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return {"bbox": (min(xs), min(ys), max(xs), max(ys)), "share": len(pts) / (n * n), "points": pts}


def _inside(pt: tuple[float, float], boxes: list, pad: float = 0.03) -> bool:
    return any(x0 - pad <= pt[0] <= x1 + pad and y0 - pad <= pt[1] <= y1 + pad for x0, y0, x1, y1 in boxes)


def check_edit_region(images: dict[str, Path], regions: list | None = None, th: dict | None = None) -> tuple[list[dict], list[dict]]:
    """layout edit-from-1: ส่วนที่เปลี่ยนของ 2-product / 4-result เทียบ 1-problem ต้องอยู่ในกรอบที่ brief.json edit_region ระบุ
    (box normalized [x0,y0,x1,y1] เช่น หน้าต่าง + จุดแสงบนโซฟา); ไม่มี edit_region = เตือนเมื่อเปลี่ยนกว้างผิดปกติ
    ใบ 3-in-use ข้าม (มืออยู่หน้ากรอบได้); คืน (flags, warnings)"""
    th = {"outside_share": 0.15, "wide_share": 0.45, **(th or {})}
    base = images.get("1-problem.png")
    flags: list[dict] = []
    warns: list[dict] = []
    if not base:
        return flags, warns
    for name in ("2-product.png", "4-result.png"):
        path = images.get(name)
        if not path:
            continue
        ch = changed_region(base, path)
        if not ch["points"]:
            flags.append({"image": name, "code": "edit_no_change", "detail": f"{name} ไม่ต่างจาก 1-problem"})
            continue
        if regions:
            out = sum(1 for p in ch["points"] if not _inside(p, regions)) / len(ch["points"])
            if out > th["outside_share"]:
                flags.append({"image": name, "code": "edit_outside_region",
                              "detail": f"{out:.0%} ของส่วนที่เปลี่ยนอยู่นอกกรอบ edit_region (bbox {tuple(round(v, 2) for v in ch['bbox'])})"})
        elif ch["share"] > th["wide_share"]:
            warns.append({"image": name, "code": "edit_wide_warn",
                          "detail": f"เปลี่ยน {ch['share']:.0%} ของภาพ (ดูด้วยตา: ฉาก/สัดส่วนต้องเท่าใบ 1; ใส่ edit_region ใน brief.json เพื่อเช็คอัตโนมัติ)"})
    return flags, warns


def check_images(images: dict[str, Path], th: dict | None = None, skip_duplicate: bool = False) -> list[dict]:
    """คืน flags [{image, code, detail}] (ว่าง = ผ่าน); skip_duplicate: layout edit-from-1 ทุกใบเป็นฉากเดียวกันโดยตั้งใจ"""
    th = {**TH, **(th or {})}
    flags: list[dict] = []
    hashes: dict[str, int] = {}
    for name, path in images.items():
        with Image.open(path) as im:
            rgb = im.convert("RGB")
        if min(rgb.size) < th["min_side"]:
            flags.append({"image": name, "code": "too_small", "detail": f"{rgb.size[0]}x{rgb.size[1]}"})
        stat = ImageStat.Stat(rgb.convert("L"))
        mean, std = stat.mean[0], stat.stddev[0]
        if std < th["min_std"]:
            flags.append({"image": name, "code": "blank", "detail": f"std {std:.1f}"})
        elif not th["mean_lo"] <= mean <= th["mean_hi"]:
            flags.append({"image": name, "code": "exposure", "detail": f"mean {mean:.0f}"})
        hashes[name] = _dhash(rgb)
        if name in COMPOSITION_CHECKED and std >= th["min_std"]:
            c = composition_stats(rgb)
            if c["offset"] > th["center_offset"]:
                flags.append({"image": name, "code": "off_center", "detail": f"offset {c['offset']}"})
            if c["border_share"] > th["border_share"]:
                flags.append({"image": name, "code": "crowded_edge", "detail": f"border {c['border_share']}"})
    names = [] if skip_duplicate else list(hashes)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            d = _hamming_distance(hashes[a], hashes[b])
            if d <= th["dup_bits"]:
                flags.append({"image": b, "code": "near_duplicate", "detail": f"{a} vs {b} hamming {d}"})
    return flags


def _read_brief(pkg: Path) -> dict:
    try:
        data = json.loads((pkg / "brief.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def check_package(pkg: Path, root: Path | None = None) -> dict:
    """pre-QA ของ pack: image checks + room-check; เขียน pre-qa.json; regen = ชื่อรูปที่ควร gen ใหม่"""
    from scripts.room_check import check_package as room_check_package
    gen = gen_dir(pkg)
    names = image_names(pkg)
    missing = [n for n in names if not (gen / n).is_file()]
    if missing:
        return {"ok": False, "error": f"ไม่ครบ 4 รูป: {missing}", "flags": [], "regen": list(missing)}
    from scripts.pack_layout import BA_V1, layout_of
    brief = _read_brief(pkg)
    from scripts.brief import is_edit_from_1
    edit1 = layout_of(pkg) == BA_V1 and is_edit_from_1(brief)
    flags = check_images({n: gen / n for n in names}, skip_duplicate=edit1)
    warnings: list[dict] = []
    if layout_of(pkg) == BA_V1:
        sl_flags, warnings = check_scene_lock({n: gen / n for n in names})
        flags += sl_flags
        if edit1:
            ef, ew = check_edit_region({n: gen / n for n in names}, brief.get("edit_region") or None)
            flags += ef
            warnings += ew
    room = room_check_package(pkg, root)
    for text in room.get("flags", []):
        name = text.split(":", 1)[0]
        flags.append({"image": name if name in names else "", "code": "room", "detail": text})
    regen = sorted({f["image"] for f in flags if f["image"] in names})
    res = {"ok": not flags, "flags": flags, "warnings": warnings, "regen": regen}
    (pkg / "pre-qa.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--package", nargs="+", required=True)
    args = ap.parse_args(argv)
    rc = 0
    for p in args.package:
        res = check_package(Path(p))
        print(json.dumps({"package": p, **res}, ensure_ascii=False))
        rc = rc or (0 if res["ok"] else 1)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
