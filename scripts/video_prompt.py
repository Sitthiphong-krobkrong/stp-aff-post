"""video_prompt — สร้าง Google Flow prompt ของ pack อัตโนมัติ (template ล้วน 0 AI tokens)

เขียน <pack>/video-prompt.md ประกอบด้วย
  1. Preflight  : VSS/tier/category, ภาพ 4 รูปครบ+เป็นแนวตั้ง, risk flag ของสินค้า
  2. Variant A  : Universal Master Prompt verbatim (default ตาม rules/video.md ห้ามแก้)
  3. Variant B  : adaptive-v1 (EXPERIMENTAL, version แยกตาม videos/README.md section 7)
                  = Universal + PRODUCT ADDENDUM จาก product.json / brief.json / VSS category
                  ไม่ hardcode ชื่อสินค้า ไม่แต่งสเปก ไม่ใส่ demo ฟังก์ชันที่ไม่เห็นในภาพ

ยังต้องอัปโหลดภาพและกด generate เองใน Flow (ไม่มี API)
"""

from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

from scripts.video_flow import BEATS, beats, master_prompt
from scripts.vss import score_product

ROOT = Path(__file__).resolve().parent.parent
HANDOFF = ROOT / "output" / ".handoff"
VARIANT_B_VERSION = "adaptive-v1"

# category (ชื่อจาก scripts/vss.py CATEGORIES) -> (camera hint, risk note, extra negatives)
CATEGORY_HINTS: dict[str, tuple[str, str, str]] = {
    "Everyday Carry": ("slow macro slide along edges and hardware", "รายละเอียดเล็ก/โลโก้เพี้ยนง่าย", "No resized or redrawn logos."),
    "Gadget & Desk Setup": ("smooth lateral slide across the desk surface, keep ports/buttons sharp", "ปุ่ม/พอร์ต/ไฟ LED เพี้ยนง่าย", "No invented ports, buttons or screen content."),
    "Home Decor": ("slow dolly with soft parallax, let light play across the surface", "สัดส่วนเทียบห้องเพี้ยนง่าย", "No change in object scale relative to the room."),
    "Everyday Essentials": ("gentle orbit at low angle, emphasise material and shape", "ฉลาก/ฝาเพี้ยนง่าย", "No altered labels or lids."),
    "Hand Tools": ("controlled close tracking along the tool body", "ห้ามโชว์การใช้งานที่ไม่อยู่ในภาพ", "No tool in use unless shown in the references."),
    "Camping & Travel": ("steady push-in, natural handheld feel", "ฟังก์ชันพิสูจน์ไม่ได้", "No claims of capacity or weather resistance."),
    "Cosmetics & Perfume": ("slow macro push-in on the package", "ตัวหนังสือบนฉลากเพี้ยน", "No re-lettered or blurred label text."),
    "Fashion": ("slow vertical tilt revealing fabric and cut", "ลาย/รูปทรงเพี้ยน", "No change in pattern, cut or colour."),
    "Watches & Jewelry": ("tight macro slide with specular highlights", "ของเล็ก รายละเอียดเพี้ยนง่าย", "No added gems, hands or dial markings."),
    "Demonstration-dependent": ("static-feeling gentle push-in only", "ต้องโชว์ผลลัพธ์จริง AI ไม่ควรสร้างเอง", "No spraying, cleaning, pouring or any functional demonstration."),
}
DEFAULT_HINT = ("smooth natural camera motion suited to the product", "ไม่มี baseline ของ category นี้", "")


def png_size(path: Path) -> tuple[int, int] | None:
    """อ่านขนาด PNG จาก header (ไม่พึ่ง PIL)"""
    try:
        with open(path, "rb") as f:
            head = f.read(24)
        if head[:8] != b"\x89PNG\r\n\x1a\n":
            return None
        return struct.unpack(">II", head[16:24])
    except OSError:
        return None


def preflight(pack: Path, product: dict) -> dict:
    res = score_product(product)
    images, warns = [], []
    for img, _key, role, _t, _tk in beats(pack):
        p = pack / "annotated" / f"{img}.png"
        size = png_size(p) if p.exists() else None
        images.append({"file": f"annotated/{img}.png", "role": role, "exists": p.exists(), "size": size})
        if not p.exists():
            warns.append(f"ไม่พบ annotated/{img}.png")
    sizes = {i["size"] for i in images if i["size"]}
    if len(sizes) > 1:
        warns.append(f"ขนาดภาพไม่เท่ากัน {sorted(sizes)} — Flow อาจ crop ไม่สม่ำเสมอ")
    if res.tier == "C":
        warns.append(f"VSS {res.score} Tier C — ข้าม Reels หรือตัดสินใจเอง")
    elif res.tier == "B":
        warns.append(f"VSS {res.score} Tier B — ต้องรีวิวผลก่อนใช้")
    if res.method == "baseline":
        warns.append("VSS มาจาก baseline (heuristic) ไม่ใช่คะแนนละเอียด")
    risk = CATEGORY_HINTS.get(res.category, DEFAULT_HINT)[1]
    return {"vss": res, "images": images, "warnings": warns, "risk": risk}


def addendum(product: dict, brief: dict, category: str, beat_rows: tuple = BEATS) -> str:
    """PRODUCT ADDENDUM ของ Variant B — ประกอบจากข้อมูลที่ verified ใน pack เท่านั้น"""
    hint, _risk, neg = CATEGORY_HINTS.get(category, DEFAULT_HINT)
    shots = brief.get("shots") or {}
    lines = ["PRODUCT ADDENDUM (experimental, " + VARIANT_B_VERSION + "):"]
    desc = str(brief.get("product") or "").strip()
    if desc:
        lines.append(f"Product identity (must stay exactly as in the references): {desc}")
    if brief.get("is_electric"):
        lines.append("The product has a power cord; keep the cord visible, with the same exit point and route, in every shot.")
    lines.append(f"Camera character for this category: {hint}.")
    for i, (_img, key, role, _t, _tk) in enumerate(beat_rows, 1):
        s = str(shots.get(key) or "").strip()
        if s:
            lines.append(f"Reference {i} ({role}) shows: {s}")
    lines.append("The reference images carry overlay arrows and callout labels; treat them as annotations and do not reproduce, "
                 "animate or move them.")
    if neg:
        lines.append(neg)
    lines.append("Keep the same room, window, furniture and props across all four shots.")
    return "\n".join(lines)


def build(pack: Path) -> tuple[str, str, str]:
    """คืน (video-prompt.md, prompt A, prompt B)"""
    pack = Path(pack)
    product = json.loads((pack / "product.json").read_text(encoding="utf-8"))
    brief = {}
    if (pack / "brief.json").exists():
        brief = json.loads((pack / "brief.json").read_text(encoding="utf-8"))
    pf = preflight(pack, product)
    res = pf["vss"]
    a = master_prompt()
    b = a + "\n\n" + addendum(product, brief, res.category, beats(pack))
    img_lines = [
        f"{n}. {i['file']} — {i['role']}" + (f" ({i['size'][0]}x{i['size'][1]})" if i["size"] else "")
        + ("" if i["exists"] else "  (ไม่พบไฟล์!)")
        for n, i in enumerate(pf["images"], 1)
    ]
    md = "\n".join([
        f"# Video prompt — {pack.name}",
        "",
        f"- VSS: {res.score} (Tier {res.tier}, {res.category}, method={res.method})",
        f"- ความเสี่ยงหลัก: {pf['risk']}",
        "- Flow: 9:16, single generation, output 1, 10-15s, ห้าม regen เกินจำเป็น",
        *([""] + [f"- WARN: {w}" for w in pf["warnings"]] if pf["warnings"] else []),
        "",
        "## อัปโหลดภาพตามลำดับ",
        *img_lines,
        "",
        "## Variant A — Universal (default, verbatim)",
        "```",
        a,
        "```",
        "",
        f"## Variant B — {VARIANT_B_VERSION} (EXPERIMENTAL: ลองเมื่อ A เพี้ยน/จืด; ลองทีละตัวเพื่อเทียบ ห้าม regen ทั้งคู่)",
        "```",
        b,
        "```",
        "",
    ])
    return md, a, b


def write(pack: Path) -> dict:
    pack = Path(pack)
    md, a, b = build(pack)
    out = pack / "video-prompt.md"
    out.write_text(md, encoding="utf-8")
    HANDOFF.mkdir(parents=True, exist_ok=True)
    pa = HANDOFF / f"flow-prompt-{pack.name}.txt"
    pb = HANDOFF / f"flow-prompt-{pack.name}-{VARIANT_B_VERSION}.txt"
    pa.write_text(a + "\n", encoding="utf-8")
    pb.write_text(b + "\n", encoding="utf-8")
    return {"md": out, "a": pa, "b": pb}


def packs_for_date(date_str: str, dirs: list[Path]) -> list[Path]:
    """pack ที่เป็น video candidate ของวันนั้น"""
    return [p for d in dirs if d.exists() for p in sorted(d.glob(f"{date_str}_*")) if (p / "video-candidate.md").exists()]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("pack", nargs="?")
    g.add_argument("--date", help="YYYY-MM-DD: ทำให้ pack ที่เป็น video candidate ของวันนั้น")
    a = ap.parse_args()
    if a.pack:
        packs = [Path(a.pack)]
    else:
        from scripts.pipeline import READY_DIR, SCHEDULED_DIR
        packs = packs_for_date(a.date, [READY_DIR, SCHEDULED_DIR])
        if not packs:
            print(f"ไม่มี video candidate ของ {a.date} (รัน video-pick ก่อน)")
            return 1
    for p in packs:
        r = write(p)
        print(f"{p.name}\n  {r['md']}\n  pbcopy < {r['a']}   # A universal\n  pbcopy < {r['b']}   # B {VARIANT_B_VERSION}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
