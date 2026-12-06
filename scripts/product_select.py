"""
SELECT — scoring/ranking สินค้าเพื่อเลือกตัวที่เหมาะโพสต์
ถ่วงน้ำหนัก: commission, ยอดขาย, มีรูป, ยังไม่เคยโพสต์
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from scripts.scrape import Product

_RISK_PATH = Path(__file__).resolve().parent.parent / "config" / "image_gen_risk.json"

MIN_COMMISSION_THB = 20.0  # estimated commission per order ต่ำกว่านี้ไม่เลือก


def _parse_min_price(price_range: str) -> float | None:
    """ดึงราคาต่ำสุด (conservative) จาก price_range string — คืน None ถ้าไม่มีตัวเลข"""
    if not price_range:
        return None
    numbers = re.findall(r"\d+(?:[.,]\d+)?", price_range)
    if not numbers:
        return None
    return min(float(n.replace(",", "")) for n in numbers)


def commission_gate_pass(product: Product) -> tuple[bool, str]:
    """ตรวจว่า estimated commission per order >= MIN_COMMISSION_THB
    คืน (passed: bool, reason: str); reason ว่างถ้าผ่าน
    - commission_rate ไม่มี → ไม่ผ่าน "commission_rate_unknown"
    - price_range parse ไม่ได้ → ไม่ผ่าน "price_unknown"
    - estimated < ฿20 → ไม่ผ่าน "commission_below_threshold"
    """
    if not product.commission_rate:
        return False, "commission_rate_unknown"
    min_price = _parse_min_price(product.price_range or "")
    if min_price is None:
        return False, "price_unknown"
    estimated = min_price * (product.commission_rate / 100.0)
    if estimated < MIN_COMMISSION_THB:
        return False, (
            f"commission_below_threshold (est={estimated:.1f} THB < {MIN_COMMISSION_THB:.0f})"
        )
    return True, ""


def image_gen_risk_screen(product: "Product") -> tuple[str, str]:
    """ตรวจว่า product type มีความเสี่ยงต่อ image_gen
    คืน (level: 'green'|'yellow'|'red', reason: str)
    - red: ห้ามเลือก — image_gen reproduce ไม่ได้แน่นอน
    - yellow: flag เพื่อตรวจ — อาจ reproduce ไม่ถูกต้อง
    - green: ผ่าน
    """
    try:
        risk_config = json.loads(_RISK_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return "green", ""

    text = f"{product.name} {product.category or ''}".lower()

    for kw in risk_config.get("red", []):
        if kw.lower() in text:
            return "red", f"keyword '{kw}' — image_gen cannot reproduce this product type accurately"

    for kw in risk_config.get("yellow", []):
        if kw.lower() in text:
            return "yellow", f"keyword '{kw}' — image_gen may struggle with exact form factor"

    return "green", ""


@dataclass
class ScoredProduct:
    """สินค้าพร้อม score สำหรับ ranking"""

    product: Product
    score: float
    breakdown: dict  # รายละเอียด score แต่ละด้าน


# น้ำหนัก scoring (ปรับได้)
WEIGHTS = {
    "commission": 0.30,   # ลดจาก 0.35 — แบ่ง 0.05 ให้ performance
    "sales": 0.25,        # ลดจาก 0.30 — แบ่ง 0.05 ให้ performance
    "has_images": 0.15,
    "freshness": 0.20,
    "performance": 0.10,  # ข้อมูล click/conversion จริงจาก Shopee Affiliate report
}


def score_product(product: Product, posted_item_ids: set[str] | None = None, perf_data: dict | None = None) -> ScoredProduct:
    """คำนวณ score สำหรับสินค้าตัวเดียว"""
    posted_item_ids = posted_item_ids or set()

    # Commission score (0-100): normalize จาก 0-20%
    comm = product.commission_rate or 0
    comm_score = min(comm / 20.0, 1.0) * 100

    # Sales score (0-100): normalize จาก 0-10000
    sales = product.sales_count or 0
    sales_score = min(sales / 10000.0, 1.0) * 100

    # Image score: มีรูป = 100, ไม่มี = 0
    img_score = 100.0 if product.image_urls else 0.0

    # Freshness score: ยังไม่เคยโพสต์ = 100, โพสต์แล้ว = 20
    fresh_score = 20.0 if product.item_id in posted_item_ids else 100.0

    # Performance score (0-100): จาก click + conversion data จริง; 50 = neutral (ไม่มีข้อมูล)
    if perf_data is not None:
        from scripts.performance import get_performance_score
        perf_score = get_performance_score(product.item_id or "", perf_data)
    else:
        perf_score = 50.0

    # Weighted total
    total = (
        WEIGHTS["commission"] * comm_score
        + WEIGHTS["sales"] * sales_score
        + WEIGHTS["has_images"] * img_score
        + WEIGHTS["freshness"] * fresh_score
        + WEIGHTS["performance"] * perf_score
    )

    breakdown = {
        "commission": round(comm_score, 1),
        "sales": round(sales_score, 1),
        "has_images": round(img_score, 1),
        "freshness": round(fresh_score, 1),
        "performance": round(perf_score, 1),
    }

    return ScoredProduct(product=product, score=round(total, 2), breakdown=breakdown)


def rank_products(
    products: list[Product],
    posted_item_ids: set[str] | None = None,
    top_n: int = 10,
) -> list[ScoredProduct]:
    """Rank สินค้าตาม score — return top N"""
    from scripts.performance import load_performance
    perf_data = load_performance()
    scored = [score_product(p, posted_item_ids, perf_data) for p in products]
    scored.sort(key=lambda s: s.score, reverse=True)
    return scored[:top_n]
