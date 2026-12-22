"""
theme_snippet — หาสินค้าตามธีมด้วย snippet paste ครั้งเดียว (ต่อยอดจาก offer_snippet)

ธีม A (ของรับปีใหม่): จัดบ้าน / ทำความสะอาด / ของขวัญชิ้นเล็ก
paste ครั้งเดียวได้รูป ราคา ยอดขาย rating คอม สต็อก ร้าน และ Sub ID link ของตัวที่ผ่านเกณฑ์ขั้นต่ำ

Usage:
    python3 scripts/theme_snippet.py                       # สร้าง snippet -> output/.handoff/theme-<date>.js
    python3 scripts/theme_snippet.py --sheet <scrape.json> # คัดตามเกณฑ์ขั้นต่ำ -> ภาพเลขให้เลือก
    python3 scripts/theme_snippet.py --sheet <scrape.json> --ids 111,222   # เฉพาะตัวที่คัดมือ (เรียงตามที่ใส่)
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import offer_snippet
from scripts.product_select import FIRST_SALE_FILTERS, _NON_EVERYDAY_PATH, _parse_min_price
from scripts.product_type import _CONFIG_PATH as TYPES_PATH
from scripts.product_type import type_key

HANDOFF_DIR = Path("output") / ".handoff"
RECENT_DAYS = 14
TOP_N_LINKS = 40

# [คำค้นสั้น, slug สำหรับ Sub ID]
KEYWORDS = [
    ["ที่จัดระเบียบ", "Organizer"], ["ชั้นวางของ", "Shelf"], ["ที่แขวนประตู", "DoorHanger"],
    ["กล่องลิ้นชัก", "DrawerBox"], ["ที่จัดสายไฟ", "CableOrganizer"], ["ไม้ปัดฝุ่น", "Duster"],
    ["ที่ปาดน้ำ", "Squeegee"], ["เครื่องดูดฝุ่น", "Vacuum"], ["พรมเช็ดเท้า", "DoorMat"],
    ["ของขวัญปีใหม่", "NewYearGift"], ["กล่องเครื่องประดับ", "JewelryBox"],
    ["ผ้าเช็ดตัว", "Towel"], ["สลิปเปอร์", "Slippers"],
]

# สารเคมี/ของสิ้นเปลือง
CHEMICAL_WORDS = ["น้ำยา", "สเปรย์", "ผงขจัด", "ผงซัก", "ผงล้าง", "เจลล้าง", "เม็ดฟู่", "สารฟอก",
                  "ยาฆ่า", "กาวกัน", "กาวซึม", "คราบกาว", "ดับกลิ่น"]
# ประเภทที่โพสต์ไปแล้วแต่ยังไม่มี family ใน product_types.json
EXTRA_TYPE_WORDS = ["ไรฝุ่น", "ม่าน", "มู่ลี่", "ก้านไม้หอม", "มีดขูด", "ที่ขูด", "ล้างเครื่อง"]


def recent_types(today: date, index: list[dict], scheduled: list[dict]) -> set[str]:
    """type ที่โพสต์ใน RECENT_DAYS วันล่าสุด หรือยังอยู่ในคิว"""
    since = f"{today - timedelta(days=RECENT_DAYS):%Y-%m-%d}"
    keys = {type_key(e.get("product_type") or "", e.get("folder") or "")
            for e in index if (e.get("posted_date") or "") >= since}
    keys |= {type_key(j.get("product_type") or "", j.get("name") or "") for j in scheduled}
    return keys - {""}


def _load_recent_types(today: date) -> set[str]:
    from scripts import pipeline
    scheduled = [json.loads(f.read_text(encoding="utf-8"))
                 for f in (Path("output") / "scheduled").glob("*/product.json")]
    return recent_types(today, pipeline._load_published_index(), scheduled)


def excluded_names(types: set[str]) -> list[str]:
    """keyword ชื่อสินค้าที่ snippet และ sheet ต้องตัดออก"""
    from scripts import pipeline
    families = json.loads(TYPES_PATH.read_text(encoding="utf-8")).get("families", [])
    words = [kw for family, kws in families if family in types for kw in kws]
    words += json.loads(_NON_EVERYDAY_PATH.read_text(encoding="utf-8")).get("keywords", [])
    words += pipeline._load_veto()[1] + CHEMICAL_WORDS + EXTRA_TYPE_WORDS
    return sorted({w.lower() for w in words})


def rejected_ids(handoff: Path = HANDOFF_DIR) -> set[str]:
    """สินค้าใน shortlist 27 ธ.ค. ที่ STP ไม่เอา"""
    out: set[str] = set()
    for f in handoff.glob("shortlist-2026-12-27-pick*.json"):
        data = json.loads(f.read_text(encoding="utf-8"))
        out |= {str(e["item_id"]) for e in data.get("primaries", []) + data.get("spares", [])}
    return out


def build_config(link_date: date, exclude_ids: set[str], exclude_names: list[str]) -> dict:
    cfg = offer_snippet.build_config(link_date, [], KEYWORDS, [], exclude_ids, TOP_N_LINKS)
    cfg["link"].update(min_sales=FIRST_SALE_FILTERS["min_sales"], min_rating=FIRST_SALE_FILTERS["min_rating"],
                       min_commission_thb=FIRST_SALE_FILTERS["min_commission_thb"])
    cfg.update(exclude_names=exclude_names, sort_types=[1, 2], pages=1)
    return cfg


def floor_pass(p: dict, exclude_ids: set[str], exclude_names: list[str]) -> bool:
    """เกณฑ์ขั้นต่ำ: 100-400 บาท, ขาย 5k+, rating 4.8+, คอมถึงขั้นต่ำ, มีของ"""
    f = FIRST_SALE_FILTERS
    price = _parse_min_price(p.get("price_range") or "") or 0
    name = (p.get("name") or "").lower()
    return (str(p.get("item_id")) not in exclude_ids
            and not any(w in name for w in exclude_names if not w.isascii())
            and f["min_price"] <= price <= f["max_price"]
            and (p.get("sales_count") or 0) >= f["min_sales"]
            and (p.get("rating") or 0) >= f["min_rating"]
            and price * (p.get("commission_rate") or 0) / 100 >= f["min_commission_thb"]
            and p.get("stock") != 0)


def sheet_entries(data: dict, exclude_ids: set[str], exclude_names: list[str],
                  ids: list[str] | None = None) -> list[dict]:
    links = data.get("links") or {}
    passed = {str(p["item_id"]): p for p in data.get("products", []) if floor_pass(p, exclude_ids, exclude_names)}
    order = [i for i in ids if i in passed] if ids else sorted(passed, key=lambda i: -(passed[i].get("sales_count") or 0))
    return [{**passed[i], "product_type": passed[i].get("category"),
             "image_url": (passed[i].get("image_urls") or [""])[0],
             "affiliate_link": (links.get(i) or {}).get("link") or ""} for i in order]


def main() -> int:
    ap = argparse.ArgumentParser(description="One-paste themed product search")
    ap.add_argument("--link-date", default="2026-12-27", help="วันโพสต์ที่ใช้ใน Sub_id4")
    ap.add_argument("--sheet", help="offer-scrape-<date>.json ที่ได้จาก snippet")
    ap.add_argument("--ids", help="item_id คั่นด้วย , (คัดมือ)")
    args = ap.parse_args()

    from scripts import pipeline
    today = date.today()
    ids_out = offer_snippet._exclude_ids() | rejected_ids()
    names_out = excluded_names(_load_recent_types(today))

    if args.sheet:
        from scripts.candidate_grid import build_grid
        data = json.loads(Path(args.sheet).read_text(encoding="utf-8"))
        ids = args.ids.split(",") if args.ids else None
        entries = sheet_entries(data, ids_out, names_out, ids)
        if not entries:
            print(f"ไม่มีตัวผ่านเกณฑ์ (scrape ได้ {len(data.get('products', []))} ตัว)")
            return 1
        out = HANDOFF_DIR / f"theme-{'pick' if ids else 'all'}-{today}.json"
        payload = {"primaries": entries, "spares": []}
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(build_grid(payload, out.with_suffix(".png"), title="รับปีใหม่"))
        print(f"{len(entries)} ตัว, มีลิงก์ {sum(bool(e['affiliate_link']) for e in entries)} -> {out}")
        return 0

    js = offer_snippet.build_snippet(build_config(date.fromisoformat(args.link_date), ids_out, names_out))
    path = offer_snippet.save_snippet(js, "theme")
    print(f"pbcopy < {path.resolve()}")
    print(f"keywords={len(KEYWORDS)} exclude_ids={len(ids_out)} exclude_names={len(names_out)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
