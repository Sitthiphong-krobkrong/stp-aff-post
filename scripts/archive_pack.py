"""
archive_pack — ย้าย pack ที่ไม่ใช้แล้วไป output/archive/<reason>/ (ไม่ลบ) + บันทึก output/archive/index.json

Usage:
    python3 scripts/archive_pack.py --duplicates [--apply]          # สำเนา prepare-* ของ pack ที่ published/scheduled แล้ว
    python3 scripts/archive_pack.py <dir> ... --reason dropped|stale [--apply]
default = dry-run (พิมพ์แผน); ต้องใส่ --apply ถึงจะย้ายจริง
หลังย้าย queue / status / offer_snippet ไม่เห็น pack นั้น (ทุกตัวไล่จาก prepare-*/ ready-to-post/ เท่านั้น)
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

REASONS = ("duplicate", "dropped", "stale")
LIVE_DIRS = ("published", "scheduled", "ready-to-post")


def live_item_ids(root: Path = Path("output")) -> set[str]:
    """item_id ที่มี pack จริงใน published/ scheduled/ (ready-to-post ไม่นับ: ยังไม่ตั้งเวลา)"""
    out = set()
    for d in ("published", "scheduled"):
        for f in (root / d).glob("*/product.json"):
            try:
                out.add(str(json.loads(f.read_text(encoding="utf-8")).get("item_id")))
            except (OSError, ValueError):
                continue
    return out


def duplicate_prepare_copies(root: Path = Path("output")) -> list[Path]:
    """pack ใน research/01-scrapes/prepare-*/ ที่ item_id ตรงกับ pack published/scheduled แล้ว"""
    live = live_item_ids(root)
    out = []
    for f in sorted((root / "research" / "01-scrapes").glob("prepare-*/*/product.json")):
        try:
            iid = str(json.loads(f.read_text(encoding="utf-8")).get("item_id"))
        except (OSError, ValueError):
            continue
        if iid in live:
            out.append(f.parent)
    return out


def plan_dest(pack: Path, reason: str, root: Path = Path("output")) -> Path:
    base = root / "archive" / reason / f"{pack.parent.name}__{pack.name}"
    dest, n = base, 2
    while dest.exists():
        dest = base.with_name(f"{base.name}_{n}")
        n += 1
    return dest


def archive(pack: Path, reason: str, root: Path = Path("output")) -> Path:
    if reason not in REASONS:
        raise ValueError(f"reason ต้องเป็น {REASONS}")
    if not (pack / "product.json").exists():
        raise ValueError(f"ไม่ใช่ pack (ไม่มี product.json): {pack}")
    if any(str(pack.resolve()).startswith(str((root / d).resolve()) + "/") for d in LIVE_DIRS):
        raise ValueError(f"ห้าม archive pack ใน {LIVE_DIRS}: {pack}")
    dest = plan_dest(pack, reason, root)
    dest.parent.mkdir(parents=True, exist_ok=True)
    item_id = str(json.loads((pack / "product.json").read_text(encoding="utf-8")).get("item_id"))
    shutil.move(str(pack), str(dest))
    idx_path = root / "archive" / "index.json"
    idx = json.loads(idx_path.read_text(encoding="utf-8")) if idx_path.exists() else []
    idx.append({"item_id": item_id, "from": str(pack), "to": str(dest), "reason": reason,
                "at": datetime.now().astimezone().isoformat(timespec="seconds")})
    idx_path.write_text(json.dumps(idx, ensure_ascii=False, indent=2), encoding="utf-8")
    return dest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("packs", nargs="*")
    ap.add_argument("--reason", choices=REASONS)
    ap.add_argument("--duplicates", action="store_true", help="สำเนาของ pack published/scheduled (reason=duplicate)")
    ap.add_argument("--apply", action="store_true", help="ย้ายจริง (ไม่ใส่ = dry-run)")
    ap.add_argument("--root", default="output")
    a = ap.parse_args(argv)
    root = Path(a.root)
    jobs: list[tuple[Path, str]] = []
    if a.duplicates:
        jobs += [(p, "duplicate") for p in duplicate_prepare_copies(root)]
    if a.packs:
        if not a.reason:
            ap.error("ใส่ --reason ด้วยเมื่อระบุ pack")
        jobs += [(Path(p), a.reason) for p in a.packs]
    if not jobs:
        print("ไม่มี pack ให้ย้าย")
        return 0
    for pack, reason in jobs:
        try:
            if a.apply:
                print(f"moved [{reason}] {pack.name} -> {archive(pack, reason, root)}")
            else:
                print(f"dry-run [{reason}] {pack} -> {plan_dest(pack, reason, root)}")
        except ValueError as e:
            print(f"skip: {e}", file=sys.stderr)
    if not a.apply:
        print("dry-run เท่านั้น: เพิ่ม --apply เพื่อย้ายจริง")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
