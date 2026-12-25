"""order_attribution — map order ใน Shopee Conversion Report กลับไปหาโพสต์ผ่าน Sub ID

Usage:
    python3 scripts/order_attribution.py --csv click-reports/<conversion>.csv [--show]
    python3 scripts/order_attribution.py --show            # สรุปจาก data/orders.json ที่ import แล้ว

เก็บระดับ order ใน data/orders.json (key = order_id:purchased_item_id, import ซ้ำได้)
แต่ละ order ได้: post_item_id + variant (A/B) จาก Sub ID, pack (โฟลเดอร์โพสต์), status, commission, organic?
ไม่ organic เมื่อ: อยู่ใน data/report_exclusions.json (order_ids / items), สั่งก่อนเวลาโพสต์,
หรือ Sub ID ไม่ชี้ไปโพสต์ใดเลย (unattributed — ไม่นับเป็นผลของโพสต์)
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts import import_performance as ip
from scripts.ab_variant import parse_variant

TZ = ZoneInfo("Asia/Bangkok")
ROOT = Path(__file__).resolve().parent.parent
ORDERS_PATH = ROOT / "data" / "orders.json"
EXCLUSIONS_PATH = ROOT / "data" / "report_exclusions.json"
PKG_DIRS = ("output/scheduled", "output/published")
_PKG_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})_(\d{2})(\d{2})-")

_COL_ORDER_TIME = ("เวลาที่ทำการสั่งซื้อ", "เวลาสั่งซื้อ", "order time", "order_time", "purchase time")
_COL_PRICE = ("ราคา(฿)", "ราคา", "price", "gmv", "ยอดซื้อ(฿)")
_COL_ITEM_NAME = ("ชื่อสินค้า", "item name", "product name")
_TIME_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M")


def _read(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _parse_time(s: str) -> str | None:
    s = (s or "").strip()
    for fmt in _TIME_FORMATS:
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=TZ).isoformat(timespec="seconds")
        except ValueError:
            continue
    return None


def _money(s) -> float:
    try:
        return float(str(s or "0").replace(",", "").replace("฿", "").strip() or 0)
    except ValueError:
        return 0.0


def load_pack_index(root: Path = ROOT) -> dict[str, list[dict]]:
    """item_id -> [{folder, when(iso)}] จาก pack ที่ schedule/publish แล้ว (เรียงตามเวลา)"""
    idx: dict[str, list[dict]] = {}
    for d in PKG_DIRS:
        base = root / d
        for pkg in sorted(base.glob("*/")) if base.exists() else []:
            m = _PKG_RE.match(pkg.name)
            prod = _read(pkg / "product.json")
            item = str(prod.get("item_id") or "")
            if not m or not item:
                continue
            when = datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}:{m.group(3)}").replace(tzinfo=TZ)
            idx.setdefault(item, []).append({"folder": pkg.name, "when": when.isoformat(timespec="minutes")})
    for v in idx.values():
        v.sort(key=lambda x: x["when"])
    return idx


def find_pack(post_item: str, order_time: str | None, packs: dict[str, list[dict]]) -> dict | None:
    """pack ล่าสุดของ item นี้ที่โพสต์ก่อน order; ไม่รู้เวลา order -> pack แรก; ไม่มีเลย -> None"""
    cands = packs.get(post_item) or []
    if not cands:
        return None
    if not order_time:
        return cands[0]
    before = [c for c in cands if c["when"] <= order_time]
    return before[-1] if before else cands[0]


def is_excluded(order_id: str, purchased: str, post_item: str, exclusions: dict) -> str | None:
    """คืนเหตุผลถ้า STP ระบุว่า non-organic (ระดับ order_id ก่อน แล้วค่อยระดับ item)"""
    for e in exclusions.get("order_ids", []):
        if str(e.get("order_id")) == order_id:
            return str(e.get("note") or "excluded by order_id")
    for e in exclusions.get("items", []):
        if str(e.get("item_id")) in (purchased, post_item):
            return str(e.get("note") or "excluded by item_id")
    return None


def classify(rec: dict, packs: dict[str, list[dict]], exclusions: dict) -> dict:
    """เติม pack/organic/reason ให้ record (ไม่แก้ field ที่มาจาก CSV)"""
    pack = find_pack(rec["post_item_id"], rec["order_time"], packs) if rec["post_item_id"] else None
    rec["pack"] = pack["folder"] if pack else None
    why = is_excluded(rec["order_id"], rec["purchased_item_id"], rec["post_item_id"], exclusions)
    if why:
        rec["organic"], rec["reason"] = False, f"excluded: {why}"
    elif not rec["post_item_id"]:
        rec["organic"], rec["reason"] = False, "unattributed: Sub ID ไม่มี item id"
    elif not pack:
        rec["organic"], rec["reason"] = False, "unattributed: ไม่พบโพสต์ของ item นี้"
    elif rec["order_time"] and rec["order_time"] < pack["when"]:
        rec["organic"], rec["reason"] = False, "pre-post: สั่งก่อนเวลาโพสต์"
    else:
        rec["organic"], rec["reason"] = True, ""
    return rec


def parse_conversion_csv(path: Path, legacy_map: dict[str, str] | None = None) -> list[dict]:
    """อ่าน Conversion Report -> record ต่อแถว (ยังไม่ classify). ไม่ใช่ conversion format -> []"""
    out: list[dict] = []
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        h = list(rd.fieldnames or [])
        col_order = ip._find_col(h, ip._COL_ORDER_ID)
        if not col_order:
            return []
        col_item, col_sub = ip._find_col(h, ip._COL_ITEM_ID), ip._find_col(h, ip._COL_SUB_ID)
        col_status, col_comm = ip._find_col(h, ip._COL_ORDER_STATUS), ip._find_col(h, ip._COL_NET_COMMISSION)
        col_time, col_price = ip._find_col(h, _COL_ORDER_TIME), ip._find_col(h, _COL_PRICE)
        col_name = ip._find_col(h, _COL_ITEM_NAME)
        for row in rd:
            order_id = str(row.get(col_order, "")).strip()
            if not order_id:
                continue
            sub = ip._sub_id_from_row(row, h, col_sub).strip()
            status = str(row.get(col_status, "")).strip() if col_status else ""
            out.append({
                "order_id": order_id,
                "purchased_item_id": str(row.get(col_item, "")).strip() if col_item else "",
                "purchased_name": str(row.get(col_name, "")).strip()[:60] if col_name else "",
                "sub_id": sub.rstrip("-"),
                "post_item_id": ip.parse_item_id(sub, legacy_map) or "",
                "variant": parse_variant(sub) or "-",
                "status": status,
                "cancelled": any(c in status.lower() for c in ip._CANCELLED),
                "commission_thb": round(_money(row.get(col_comm)) if col_comm else 0.0, 2),
                "price_thb": round(_money(row.get(col_price)) if col_price else 0.0, 2),
                "order_time": _parse_time(str(row.get(col_time, ""))) if col_time else None,
            })
    return out


def record_orders(csv_paths: list[Path], root: Path = ROOT, orders_path: Path | None = None) -> dict:
    """import -> data/orders.json (upsert ตาม order_id:item; สถานะ/ค่าคอมอัปเดตตามไฟล์ล่าสุด) + classify ใหม่ทั้งหมด"""
    orders_path = orders_path or root / "data" / "orders.json"
    store = _read(orders_path).get("orders", {})
    legacy = ip.build_legacy_sub_id_map(root)
    new = 0
    for p in csv_paths:
        for rec in parse_conversion_csv(Path(p), legacy):
            key = f"{rec['order_id']}:{rec['purchased_item_id']}"
            new += key not in store
            store[key] = rec
    packs, exclusions = load_pack_index(root), _read(root / "data" / "report_exclusions.json")
    for rec in store.values():  # classify ใหม่ทุกครั้ง: exclusions/pack อาจเปลี่ยนหลัง import
        classify(rec, packs, exclusions)
    orders_path.parent.mkdir(parents=True, exist_ok=True)
    orders_path.write_text(json.dumps({"orders": store}, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"new": new, "total": len(store)}


def summarize(orders: dict) -> dict:
    """นับเฉพาะ order ที่ไม่ยกเลิก; organic แยกตาม variant/pack"""
    live = [o for o in orders.values() if not o.get("cancelled")]
    org = [o for o in live if o.get("organic")]
    by_variant: dict[str, dict] = {}
    by_pack: dict[str, dict] = {}
    for o in org:
        for d, k in ((by_variant, o["variant"]), (by_pack, o["pack"])):
            e = d.setdefault(k, {"orders": 0, "commission_thb": 0.0})
            e["orders"] += 1
            e["commission_thb"] = round(e["commission_thb"] + o["commission_thb"], 2)
    return {"organic": len(org), "excluded": len(live) - len(org), "cancelled": len(orders) - len(live),
            "commission_thb": round(sum(o["commission_thb"] for o in org), 2),
            "by_variant": by_variant, "by_pack": by_pack,
            "non_organic": [o for o in live if not o.get("organic")]}


def render(orders: dict) -> str:
    s = summarize(orders)
    L = [(f"orders: organic {s['organic']} | non-organic {s['excluded']} | ยกเลิก {s['cancelled']} | "
         f"ค่าคอม organic ฿{s['commission_thb']:,.2f}")]
    for v, e in sorted(s["by_variant"].items()):
        L.append(f"  variant {v}: {e['orders']} order, ฿{e['commission_thb']:,.2f}")
    for k, e in sorted(s["by_pack"].items()):
        L.append(f"  {k}: {e['orders']} order, ฿{e['commission_thb']:,.2f}")
    for o in s["non_organic"]:
        L.append(f"  [ไม่นับ] {o['order_id']} ({o['purchased_item_id']}): {o['reason']}")
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description="Attribute Shopee orders to posts via Sub ID")
    ap.add_argument("--csv", nargs="*", default=[], help="Conversion report CSV(s)")
    ap.add_argument("--show", action="store_true", help="แสดงสรุปจาก data/orders.json")
    a = ap.parse_args()
    if a.csv:
        r = record_orders([Path(p) for p in a.csv])
        print(f"imported: new {r['new']}, total {r['total']} -> {ORDERS_PATH}")
    if a.show or not a.csv:
        print(render(_read(ORDERS_PATH).get("orders", {})))
    return 0


if __name__ == "__main__":
    sys.exit(main())
