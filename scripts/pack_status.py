"""
pack_status — ต่อ pack: อยู่ขั้นไหน, ใครต้องลงมือ, คำสั่ง copy-paste ที่ตรงตัว (ไม่ต้องถามว่า "เหลืออะไร")
อ่านจากไฟล์จริงผ่าน prepare_assets.queue_state (ไม่มี state แยก) + shortlist ที่ยังไม่ถูกเลือก
"""

from __future__ import annotations

import json
from pathlib import Path

from scripts.archive_pack import duplicate_prepare_copies
from scripts.prepare_assets import queue_state

# (ขั้น, ผู้ลงมือ, ข้อความ, template คำสั่ง — {pkg} = path ของ pack)
STAGES = {
    "ref_512": ("STP", "รูป listing โหลดไม่ได้", "python3 scripts/pipeline.py prepare --help"),
    "sub_id_link": ("STP", "ต้องมี link A/B + offer สด",
                    "python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py"),
    "offer_live": ("STP", "offer evidence ยังไม่ผ่าน",
                   "python3 scripts/offer_snippet.py --packs   # ถ้า offer_apply บอก manual ให้รัน offer-verify ตามที่พิมพ์"),
    "caption": ("AI", "เขียน caption", "python3 scripts/pipeline.py lint-caption --package {pkg} --sync"),
    "brief": ("AI", "เติม brief.json", "python3 scripts/pipeline.py render-brief --package {pkg}"),
    "images": ("Codex", "gen รูป", "python3 scripts/pipeline.py queue   # handoff ให้ Codex ตาม image-generation.md"),
}
ORDER = list(STAGES)


def pack_dirs(root: Path = Path("output")) -> list[Path]:
    dirs = [f.parent for f in (root / "ready-to-post").glob("*/product.json")]
    dups = set(duplicate_prepare_copies(root))  # สำเนาของ pack ที่ published/scheduled แล้ว ไม่ใช่งานค้าง
    dirs += [f.parent for f in (root / "research" / "01-scrapes").glob("prepare-*/*/product.json") if f.parent not in dups]
    return sorted(set(dirs))


def pack_report(pkg: Path) -> dict:
    st = queue_state(pkg)
    waiting = next((k for k in ORDER if not st["checks"].get(k)), None)
    if waiting is None:
        return {"pack": pkg.name, "stage": "qa_overlay", "owner": "AI", "what": "visual QA + callout + overlay แล้ว dry-run",
                "cmd": f"python3 scripts/pipeline.py qa --help  # pack: {pkg}"}
    owner, what, cmd = STAGES[waiting]
    return {"pack": pkg.name, "stage": waiting, "owner": owner, "what": what, "cmd": cmd.format(pkg=pkg)}


def pending_shortlists(handoff: Path = Path("output/.handoff")) -> list[dict]:
    """shortlist ที่ STP ยังไม่ได้เลือก (ยังไม่มี pack ของวันนั้น) พร้อม grid รูป"""
    out = []
    for f in sorted(handoff.glob("shortlist-*.json")):
        d = f.stem.removeprefix("shortlist-")
        if list(Path("output/ready-to-post").glob(f"{d}_*")) or list(Path("output/scheduled").glob(f"{d}_*")):
            continue
        png = f.with_suffix(".png")
        out.append({"date": d, "grid": str(png) if png.exists() else None,
                    "cmd": f"open {png}" if png.exists() else f"python3 scripts/candidate_grid.py {f}"})
    return out


def render(root: Path = Path("output")) -> str:
    reports = [pack_report(p) for p in pack_dirs(root)]
    lines = ["=== Pack Plan (ใครต้องลงมือ + คำสั่ง) ==="]
    if reports:
        by_stage: dict[str, int] = {}
        for r in reports:
            by_stage[r["stage"]] = by_stage.get(r["stage"], 0) + 1
        lines.append("  batch: " + ", ".join(f"{k}={v}" for k, v in by_stage.items()) + f" (รวม {len(reports)} pack)")
    sl = pending_shortlists()
    for s in sl:
        lines.append(f"  [STP] shortlist {s['date']} รอเลือกเลข -> {s['cmd']}")
    if not reports and not sl:
        lines.append("  (ไม่มี pack ค้าง)")
    for r in reports:
        lines.append(f"  [{r['owner']}] {r['pack']}: {r['what']}")
        lines.append(f"      $ {r['cmd']}")
    stp = sorted({r["cmd"] for r in reports if r["owner"] == "STP"})
    if stp:
        lines.append("  สรุปที่ STP ต้องทำ (รวมเป็นรอบเดียว):")
        lines += [f"    $ {c}" for c in stp]
    return "\n".join(lines)


if __name__ == "__main__":
    print(render())
