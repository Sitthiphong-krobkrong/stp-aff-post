"""
import_performance — import Shopee Affiliate click/order report เข้า data/performance.json

Usage:
    python scripts/import_performance.py --csv <path>

CSV format expected (Shopee Affiliate รายงานคลิก):
    item_id, clicks, orders, commission_thb
    (column names ตรงนี้หรือ Thai equivalents — ดู --show-columns เพื่อตรวจ)

Example:
    python scripts/import_performance.py --csv reports/2026-12.csv
    python scripts/import_performance.py --csv reports/2026-12.csv --show-columns
"""
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PERFORMANCE_PATH = Path(__file__).resolve().parent.parent / "data" / "performance.json"

# column name mappings (Thai <-> English)
_COL_ITEM_ID = ("item_id", "รหัสสินค้า", "itemid")
_COL_CLICKS = ("clicks", "คลิก", "จำนวนคลิก")
_COL_ORDERS = ("orders", "รายการ", "คำสั่งซื้อ", "จำนวนคำสั่งซื้อ")
_COL_COMMISSION = ("commission_thb", "คอมมิชชัน", "commission", "รายได้ (thb)")


def _find_col(headers: list[str], candidates: tuple[str, ...]) -> str | None:
    lower = [h.lower().strip() for h in headers]
    for c in candidates:
        if c.lower() in lower:
            return headers[lower.index(c.lower())]
    return None


def _load_existing() -> dict:
    if not PERFORMANCE_PATH.exists():
        return {}
    try:
        return json.loads(PERFORMANCE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def import_csv(csv_path: str, show_columns: bool = False) -> int:
    """Import จาก Shopee Affiliate CSV report"""
    today = datetime.now(ZoneInfo("Asia/Bangkok")).date().isoformat()
    data = _load_existing()
    count = 0

    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []

        if show_columns:
            print(f"Columns found: {headers}")
            return 0

        col_item = _find_col(list(headers), _COL_ITEM_ID)
        col_clicks = _find_col(list(headers), _COL_CLICKS)
        col_orders = _find_col(list(headers), _COL_ORDERS)
        col_comm = _find_col(list(headers), _COL_COMMISSION)

        if not col_item:
            print(f"ERROR: ไม่พบ column item_id ใน {headers}", file=sys.stderr)
            print("ใช้ --show-columns เพื่อดู columns ที่มี", file=sys.stderr)
            return 0

        for row in reader:
            item_id = str(row.get(col_item, "")).strip()
            if not item_id or not item_id.isdigit():
                continue

            clicks = int(float(row.get(col_clicks, 0) or 0)) if col_clicks else 0
            orders = int(float(row.get(col_orders, 0) or 0)) if col_orders else 0
            revenue = float(row.get(col_comm, 0) or 0) if col_comm else 0.0

            if item_id not in data:
                data[item_id] = {"clicks": 0, "orders": 0, "revenue_thb": 0.0}

            data[item_id]["clicks"] = data[item_id].get("clicks", 0) + clicks
            data[item_id]["orders"] = data[item_id].get("orders", 0) + orders
            data[item_id]["revenue_thb"] = round(data[item_id].get("revenue_thb", 0.0) + revenue, 2)
            data[item_id]["last_updated"] = today
            count += 1

    PERFORMANCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    PERFORMANCE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Imported {count} records -> {PERFORMANCE_PATH}")
    return count


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Import Shopee Affiliate performance report")
    parser.add_argument("--csv", required=True, help="CSV report path")
    parser.add_argument("--show-columns", action="store_true", help="Show CSV columns and exit")
    args = parser.parse_args()
    import_csv(args.csv, show_columns=args.show_columns)


if __name__ == "__main__":
    main()
