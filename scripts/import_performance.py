"""
import_performance — import Shopee Affiliate click/order report เข้า data/performance.json

Usage:
    python scripts/import_performance.py --csv <path>

รองรับ 3 format:
  1. Click report (รายงานคลิก): Sub_id + รหัสคลิก + อ้างอิง — 1 row = 1 click (แยก Facebook/Others)
  2. Conversion report (รายงานคำสั่งซื้อ): มี order id — 1 row = 1 order item, attribute ด้วย Sub_id
  3. Aggregate report: item_id + clicks/orders/commission
Import ซ้ำได้ (idempotent) — จำ click id / order id ไว้ใน data/performance_seen.json

Example:
    python scripts/import_performance.py --csv click-reports/report.csv
    python scripts/import_performance.py --csv click-reports/report.csv --show-columns
    python scripts/import_performance.py --rebuild --csv click-reports/click.csv click-reports/conversion.csv
"""
import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PERFORMANCE_PATH = Path(__file__).resolve().parent.parent / "data" / "performance.json"

# column name mappings (Thai <-> English)
_COL_ITEM_ID = ("item_id", "item id", "รหัสสินค้า", "itemid", "รหัสรายการสินค้า")
_COL_SUB_ID = ("sub_id", "sub id", "subid")
_COL_CLICKS = ("clicks", "คลิก", "จำนวนคลิก")
_COL_ORDERS = ("orders", "รายการ", "คำสั่งซื้อ", "จำนวนคำสั่งซื้อ")
_COL_COMMISSION = ("commission_thb", "คอมมิชชัน", "commission", "รายได้ (thb)")

# ตัวช่วย parse Sub_id — รองรับทุกรูปแบบที่เคยใช้จริง:
#   v2 (4-field):      STPPicks-TrashBin-41728392854-FB20261213-   (report ต่อ 5 field ด้วย "-")
#   v1 (field ติดกัน): STPPicks-24814615774FB20261208---
#   legacy (ชื่อ):     STPPicks-TrashBinFB20261203---  → map จาก sub_id ใน product.json
_ITEM_ID_TOKEN = re.compile(r"^(\d{6,})(?:FB\d{6,8})?$")
_OUTPUT_DIRS = ("output/published", "output/scheduled", "output/ready-to-post")

SEEN_PATH = PERFORMANCE_PATH.with_name("performance_seen.json")

_COL_CLICK_ID = ("รหัสคลิก", "click id", "click_id")
_COL_REFERRER = ("อ้างอิง", "อ้างอิqง", "referrer", "ช่องทาง")
_COL_ORDER_ID = ("รหัสการสั่งซื้อ", "order id", "order_id", "หมายเลขคำสั่งซื้อ", "checkout id")
_COL_ORDER_STATUS = ("สถานะการสั่งซื้อ", "order status", "สถานะ")
_COL_NET_COMMISSION = (
    "ค่าคอมมิชชั่นสุทธิของ affiliate(฿)", "ค่าคอมมิชชันสุทธิ", "ค่าคอมมิชชั่นสุทธิ",
    "affiliate net commission(฿)", "net commission", "commission_thb", "คอมมิชชัน", "commission",
)
_SUB_ID_FIELD_RE = re.compile(r"^sub[_ ]?id ?([1-5])$", re.I)
_CANCELLED = ("ยกเลิก", "cancel", "invalid", "ไม่สำเร็จ")


def _find_col(headers: list[str], candidates: tuple[str, ...]) -> str | None:
    lower = [h.lower().strip() for h in headers]
    for c in candidates:
        if c.lower() in lower:
            return headers[lower.index(c.lower())]
    return None


def _norm_key(sub_id: str) -> str:
    return re.sub(r"[^a-z0-9]", "", sub_id.lower())


def build_legacy_sub_id_map(root: Path | None = None) -> dict[str, str]:
    """map sub_id เดิมที่ไม่มี item_id (เช่น STPPicks-TrashBinFB20261203) → item_id จาก product.json"""
    base = root or Path(__file__).resolve().parent.parent
    mapping: dict[str, str] = {}
    for d in _OUTPUT_DIRS:
        for pj in (base / d).rglob("product.json"):
            try:
                data = json.loads(pj.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            item_id = str(data.get("item_id", "")).strip()
            sub = data.get("sub_id")
            if isinstance(sub, list):
                sub = "-".join(str(x) for x in sub)
            if item_id.isdigit() and isinstance(sub, str) and sub.strip():
                mapping[_norm_key(sub)] = item_id
    return mapping


def parse_item_id(sub_id: str, legacy_map: dict[str, str] | None = None) -> str | None:
    """ดึง item_id จาก Sub_id ทุก format; คืน None ถ้าไม่รู้"""
    tokens = [t for t in (sub_id or "").strip().split("-") if t]
    for t in tokens:
        m = _ITEM_ID_TOKEN.match(t)
        if m:
            return m.group(1)
    if legacy_map and tokens:
        return legacy_map.get(_norm_key(sub_id))
    return None


# backward-compatible alias
def _parse_item_id_from_sub_id(sub_id: str) -> str | None:
    return parse_item_id(sub_id)


def _load_existing() -> dict:
    if not PERFORMANCE_PATH.exists():
        return {}
    try:
        return json.loads(PERFORMANCE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _load_seen() -> dict[str, set[str]]:
    try:
        raw = json.loads(SEEN_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raw = {}
    return {"clicks": set(raw.get("clicks", [])), "orders": set(raw.get("orders", []))}


def _save_seen(seen: dict[str, set[str]]) -> None:
    SEEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    SEEN_PATH.write_text(
        json.dumps({k: sorted(v) for k, v in seen.items()}, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _entry(data: dict, item_id: str) -> dict:
    e = data.setdefault(item_id, {})
    for k, v in (("clicks", 0), ("clicks_facebook", 0), ("clicks_other", 0), ("orders", 0), ("revenue_thb", 0.0)):
        e.setdefault(k, v)
    return e


def _sub_id_from_row(row: dict, headers: list[str], col_sub: str | None) -> str:
    """Sub_id อาจมา column เดียว หรือแยก Sub_id1..Sub_id5 (conversion report)"""
    if col_sub:
        return str(row.get(col_sub, "")).strip()
    fields = sorted(
        (int(m.group(1)), h) for h in headers if (m := _SUB_ID_FIELD_RE.match(h.strip()))
    )
    return "-".join(str(row.get(h, "") or "").strip() for _, h in fields)


def import_csv(csv_path: str, show_columns: bool = False, rebuild: bool = False) -> int:
    """Import Shopee Affiliate CSV (click report / conversion report / aggregate)
    - idempotent: จำ รหัสคลิก / order id ที่ import แล้ว ไม่นับซ้ำแม้ import ไฟล์ทับกัน
    - rebuild=True: เริ่มนับใหม่ทั้งหมด (ล้าง performance.json + seen)
    """
    today = datetime.now(ZoneInfo("Asia/Bangkok")).date().isoformat()
    data = {} if rebuild else _load_existing()
    seen = {"clicks": set(), "orders": set()} if rebuild else _load_seen()
    legacy_map = build_legacy_sub_id_map()
    count = skipped = duplicate = 0
    unmapped: dict[str, int] = {}

    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = list(reader.fieldnames or [])

        if show_columns:
            print(f"Columns found: {headers}")
            return 0

        col_item = _find_col(headers, _COL_ITEM_ID)
        col_sub = _find_col(headers, _COL_SUB_ID)
        has_sub_fields = any(_SUB_ID_FIELD_RE.match(h.strip()) for h in headers)
        col_order = _find_col(headers, _COL_ORDER_ID)
        col_click_id = _find_col(headers, _COL_CLICK_ID)
        col_ref = _find_col(headers, _COL_REFERRER)
        col_status = _find_col(headers, _COL_ORDER_STATUS)
        col_comm = _find_col(headers, _COL_NET_COMMISSION)
        col_clicks = _find_col(headers, _COL_CLICKS)
        col_orders = _find_col(headers, _COL_ORDERS)

        if col_order:
            fmt = "conversion"
        elif col_sub and not col_item:
            fmt = "click_log"
        elif col_item:
            fmt = "aggregate"
        else:
            print(f"ERROR: ไม่รู้จัก format — columns: {headers}", file=sys.stderr)
            print("ใช้ --show-columns แล้วเพิ่มชื่อ column ใน import_performance.py", file=sys.stderr)
            return 0
        print(f"Format: {fmt}")
        if fmt == "conversion" and not col_comm:
            print("WARNING: ไม่พบ column ค่าคอมสุทธิ — revenue จะเป็น 0", file=sys.stderr)

        for row in reader:
            if fmt == "click_log":
                click_id = str(row.get(col_click_id, "")).strip() if col_click_id else ""
                if click_id and click_id in seen["clicks"]:
                    duplicate += 1
                    continue
                sub_val = str(row.get(col_sub, "")).strip()
                item_id = parse_item_id(sub_val, legacy_map)
                if not item_id:
                    unmapped[sub_val] = unmapped.get(sub_val, 0) + 1
                    skipped += 1
                    continue
                e = _entry(data, item_id)
                e["clicks"] += 1
                ref = str(row.get(col_ref, "")).strip().lower() if col_ref else ""
                e["clicks_facebook" if ref == "facebook" else "clicks_other"] += 1
                if click_id:
                    seen["clicks"].add(click_id)
            elif fmt == "conversion":
                sub_val = _sub_id_from_row(row, headers, col_sub)
                # attribute ไปที่สินค้าที่โพสต์ (จาก Sub_id) ไม่ใช่สินค้าที่ถูกซื้อ (อาจซื้อตัวอื่นในร้าน)
                item_id = parse_item_id(sub_val, legacy_map) or (
                    str(row.get(col_item, "")).strip() if col_item else ""
                )
                order_id = str(row.get(col_order, "")).strip()
                purchased = str(row.get(col_item, "")).strip() if col_item else ""
                order_key = f"{order_id}:{purchased}"
                if order_key in seen["orders"]:
                    duplicate += 1
                    continue
                if not item_id or not item_id.isdigit():
                    unmapped[sub_val] = unmapped.get(sub_val, 0) + 1
                    skipped += 1
                    continue
                status = str(row.get(col_status, "")).lower() if col_status else ""
                if any(c in status for c in _CANCELLED):
                    seen["orders"].add(order_key)
                    skipped += 1
                    continue
                e = _entry(data, item_id)
                e["orders"] += 1
                if col_comm:
                    raw = str(row.get(col_comm, "0") or "0").replace(",", "").replace("฿", "")
                    try:
                        e["revenue_thb"] = round(e["revenue_thb"] + float(raw), 2)
                    except ValueError:
                        pass
                if purchased and purchased != item_id:
                    e.setdefault("cross_sell_item_ids", [])
                    if purchased not in e["cross_sell_item_ids"]:
                        e["cross_sell_item_ids"].append(purchased)
                seen["orders"].add(order_key)
            else:  # aggregate
                item_id = str(row.get(col_item, "")).strip()
                if not item_id.isdigit():
                    skipped += 1
                    continue
                e = _entry(data, item_id)
                e["clicks"] += int(float(row.get(col_clicks, 0) or 0)) if col_clicks else 0
                e["orders"] += int(float(row.get(col_orders, 0) or 0)) if col_orders else 0
                if col_comm:
                    e["revenue_thb"] = round(e["revenue_thb"] + float(row.get(col_comm, 0) or 0), 2)
            data[item_id]["last_updated"] = today
            count += 1

    PERFORMANCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    PERFORMANCE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    _save_seen(seen)
    if fmt == "conversion":  # เก็บระดับ order ด้วย (attribution รายโพสต์/variant)
        try:
            from scripts.order_attribution import record_orders
            r = record_orders([Path(csv_path)], orders_path=PERFORMANCE_PATH.with_name("orders.json"))
            print(f"order attribution: new {r['new']}, total {r['total']} (ดู: python3 scripts/order_attribution.py --show)")
        except Exception as exc:  # noqa: BLE001 — ไม่ให้ aggregate import ล้มเพราะส่วนเสริม
            print(f"WARNING: order attribution ไม่สำเร็จ: {type(exc).__name__}: {exc}", file=sys.stderr)
    print(f"Imported {count} records ({skipped} skipped, {duplicate} already imported) -> {PERFORMANCE_PATH}")
    if unmapped:
        print("Sub_id ที่ map item_id ไม่ได้ (เพิ่ม sub_id ใน product.json เพื่อ map):")
        for k, v in sorted(unmapped.items(), key=lambda x: -x[1]):
            print(f"  {v:4d}  {k!r}")
    return count


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Import Shopee Affiliate performance report")
    parser.add_argument("--csv", required=True, nargs="+", help="CSV report path(s): click และ/หรือ conversion report")
    parser.add_argument("--show-columns", action="store_true", help="Show CSV columns and exit")
    parser.add_argument("--rebuild", action="store_true", help="ล้างผลเดิมแล้วนับใหม่จากไฟล์ที่ให้")
    args = parser.parse_args()
    for i, path in enumerate(args.csv):
        import_csv(path, show_columns=args.show_columns, rebuild=args.rebuild and i == 0)


if __name__ == "__main__":
    main()
