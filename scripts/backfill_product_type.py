"""
backfill_product_type — เติม product_type ให้ DB เดิม และ normalize published_index.json

Usage:
    python scripts/backfill_product_type.py            # dry-run: แสดงสิ่งที่จะเปลี่ยน
    python scripts/backfill_product_type.py --apply    # เขียนจริง (backup ไฟล์เดิมเป็น *.bak ก่อน)

- products.product_type ว่าง → ใช้ type จาก published_index (ถ้า item_id ตรง) ไม่งั้น infer จากชื่อ
- published_index.json: product_type → slug ที่ normalize แล้ว; เก็บค่าเดิมไว้ใน product_type_raw
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.db.sqlite_repo import DEFAULT_DB_PATH, SQLiteProductRepository  # noqa: E402
from scripts.product_type import infer_type_family, normalize_product_type  # noqa: E402

PUBLISHED_INDEX = Path("output/published_index.json")


def plan_index(entries: list[dict]) -> list[tuple[int, str, str]]:
    """คืน [(index, old, new)] สำหรับ entry ที่ product_type จะเปลี่ยน"""
    changes = []
    for i, e in enumerate(entries):
        old = str(e.get("product_type", ""))
        new = normalize_product_type(old)
        if new and new != old:
            changes.append((i, old, new))
    return changes


def apply_index(entries: list[dict], changes: list[tuple[int, str, str]]) -> list[dict]:
    out = [dict(e) for e in entries]
    for i, old, new in changes:
        out[i].setdefault("product_type_raw", old)
        out[i]["product_type"] = new
    return out


def plan_db(rows: list[tuple[int, str, str]], index_types: dict[str, str]) -> list[tuple[int, str]]:
    """rows: [(id, item_id, name)] ที่ product_type ว่าง → [(id, new_type)]"""
    plan = []
    for row_id, item_id, name in rows:
        new = index_types.get(item_id) or infer_type_family(name)
        if new:
            plan.append((row_id, new))
    return plan


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="เขียนจริง (default: dry-run)")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--index", type=Path, default=PUBLISHED_INDEX)
    args = parser.parse_args()

    entries = json.loads(args.index.read_text(encoding="utf-8")) if args.index.exists() else []
    idx_changes = plan_index(entries)
    new_entries = apply_index(entries, idx_changes)
    index_types = {str(e.get("item_id", "")): str(e.get("product_type", "")) for e in new_entries}

    print(f"published_index: {len(idx_changes)}/{len(entries)} entries จะถูก normalize")
    for _, old, new in idx_changes:
        print(f"  {old[:50]!r} -> {new}")

    if args.apply and args.db.exists():
        shutil.copy2(args.db, args.db.with_suffix(args.db.suffix + ".bak"))
    repo = SQLiteProductRepository(args.db)  # migration เพิ่ม column product_type อัตโนมัติ
    try:
        rows = [
            (r["id"], r["item_id"], r["name"])
            for r in repo._conn.execute("SELECT id, item_id, name FROM products WHERE product_type = ''")
        ]
        db_plan = plan_db(rows, index_types)
        print(f"DB: {len(db_plan)}/{len(rows)} rows ที่ product_type ว่างจะถูกเติม ({len(rows) - len(db_plan)} ไม่ match family)")
        if args.apply:
            repo._conn.executemany("UPDATE products SET product_type = ? WHERE id = ?", [(t, i) for i, t in db_plan])
            repo._conn.commit()
    finally:
        repo.close()

    if args.apply and idx_changes:
        shutil.copy2(args.index, args.index.with_suffix(args.index.suffix + ".bak"))
        args.index.write_text(json.dumps(new_entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("APPLIED" if args.apply else "DRY-RUN (ใส่ --apply เพื่อเขียนจริง)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
