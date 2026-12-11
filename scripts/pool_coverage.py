"""รายงานความครบของ pool จาก offer-scrape JSON: field ไหนขาด + กี่ตัวผ่าน first_sale gate

ใช้: python3 scripts/pool_coverage.py output/research/imports/offer-scrape-<date>.json
อ่านไฟล์อย่างเดียว ไม่ยิง network ไม่แตะ DB
"""

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.product_select import first_sale_gate_pass  # noqa: E402
from scripts.scrape import Product  # noqa: E402


def to_product(p: dict) -> Product:
    return Product(
        name=p.get("name", ""), shop_name=p.get("shop_name", ""),
        affiliate_link=p.get("affiliate_link", ""),
        commission_rate=p.get("commission_rate") or None,
        sales_count=p.get("sales_count"), item_id=str(p.get("item_id", "")),
        price_range=p.get("price_range", ""), rating=p.get("rating"),
        review_count=p.get("review_count"),
    )


def coverage(raw: list[dict]) -> dict:
    """คืน dict: total, missing(field->n), gate_pass, gate_reasons(reason->n)"""
    fields = ["rating", "sales_count", "price_range", "commission_rate", "review_count"]
    missing = {f: sum(1 for p in raw if not p.get(f)) for f in fields}
    reasons: Counter = Counter()
    passed = 0
    for p in raw:
        ok, why = first_sale_gate_pass(to_product(p))
        if ok:
            passed += 1
        else:
            reasons[why.split(" ")[0]] += 1
    return {"total": len(raw), "missing": missing, "gate_pass": passed,
            "gate_reasons": dict(reasons.most_common())}


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    data = json.loads(Path(sys.argv[1]).read_text())
    r = coverage(data.get("products", []))
    print(f"total={r['total']} first_sale_pass={r['gate_pass']}")
    for f, n in r["missing"].items():
        print(f"  missing {f}: {n}")
    print("  reject reasons:")
    for why, n in r["gate_reasons"].items():
        print(f"    {why}: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
