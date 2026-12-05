"""
SELECT — scoring/ranking สินค้าเพื่อเลือกตัวที่เหมาะโพสต์
ถ่วงน้ำหนัก: commission, ยอดขาย, มีรูป, ยังไม่เคยโพสต์
"""

import re
from dataclasses import dataclass

from scripts.scrape import Product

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


@dataclass
class ScoredProduct:
    """สินค้าพร้อม score สำหรับ ranking"""

    product: Product
    score: float
    breakdown: dict  # รายละเอียด score แต่ละด้าน


# น้ำหนัก scoring (ปรับได้)
WEIGHTS = {
    "commission": 0.35,  # commission สูง = คุ้มค่าโพสต์
    "sales": 0.30,       # ยอดขายเยอะ = สินค้าน่าเชื่อถือ
    "has_images": 0.15,  # มีรูป = gen รูปใหม่ได้
    "freshness": 0.20,   # ยังไม่เคยโพสต์ = ใหม่
}


def score_product(product: Product, posted_item_ids: set[str] | None = None) -> ScoredProduct:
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

    # Weighted total
    total = (
        WEIGHTS["commission"] * comm_score
        + WEIGHTS["sales"] * sales_score
        + WEIGHTS["has_images"] * img_score
        + WEIGHTS["freshness"] * fresh_score
    )

    breakdown = {
        "commission": round(comm_score, 1),
        "sales": round(sales_score, 1),
        "has_images": round(img_score, 1),
        "freshness": round(fresh_score, 1),
    }

    return ScoredProduct(product=product, score=round(total, 2), breakdown=breakdown)


def rank_products(
    products: list[Product],
    posted_item_ids: set[str] | None = None,
    top_n: int = 10,
) -> list[ScoredProduct]:
    """Rank สินค้าตาม score — return top N"""
    scored = [score_product(p, posted_item_ids) for p in products]
    scored.sort(key=lambda s: s.score, reverse=True)
    return scored[:top_n]
