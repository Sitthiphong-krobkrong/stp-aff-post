"""
SELECT — scoring/ranking สินค้าเพื่อเลือกตัวที่เหมาะโพสต์
ถ่วงน้ำหนัก: commission, ยอดขาย, มีรูป, ยังไม่เคยโพสต์
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from scripts.scrape import Product

_NON_EVERYDAY_PATH = Path(__file__).resolve().parent.parent / "config" / "non_everyday.json"
_RISK_PATH = Path(__file__).resolve().parent.parent / "config" / "image_gen_risk.json"

MIN_COMMISSION_THB = 10.0  # estimated commission per order ต่ำกว่านี้ไม่เลือก (Normal mode)
MIN_COMMISSION_THB_FIRST_SALE = 5.0  # First Sale mode — ลดเพื่อเพิ่มโอกาสได้ order แรก

# Normal mode hard filters — ตาม rules/select.md (฿100-400, ขาย >= 1,000)
NORMAL_FILTERS = {
    "min_price": 100.0,
    "max_price": 400.0,
    "min_sales": 1000,
}

# Dec 10 (docs/analysis/2026-12-posts.md): โพสต์ราคา <= ฿150 ได้ 0 คลิก → ขยับเป็น ฿100-400, social proof เข้มขึ้น
FIRST_SALE_FILTERS = {
    "min_price": 100.0,
    "max_price": 400.0,
    "min_commission_thb": MIN_COMMISSION_THB_FIRST_SALE,
    "min_rating": 4.8,
    "min_sales": 5000,
}

WEIGHTS_FIRST_SALE = {
    "price":      0.35,
    "rating":     0.30,
    "sales":      0.20,
    "commission": 0.15,
}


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


def everyday_use_gate(product: "Product") -> tuple[bool, str]:
    """ตัดของที่ไม่ใช่ใช้ในบ้านประจำวันสำหรับคนทั่วไปบน FB (งานฝีมือ/ร้านดอกไม้/อะไหล่/ของร้านค้า)
    คืน (passed, reason); อ่าน config ไม่ได้ = ผ่าน (fail-open เพราะเป็น gate เสริม)"""
    try:
        kws = json.loads(_NON_EVERYDAY_PATH.read_text(encoding="utf-8")).get("keywords", [])
    except (OSError, json.JSONDecodeError):
        return True, ""
    text = f"{getattr(product, 'name', '') or ''} {getattr(product, 'category', '') or ''}".lower()
    for kw in kws:
        if kw.lower() in text:
            return False, f"not_everyday_use (keyword '{kw}')"
    return True, ""


def normal_gate_pass(product: Product) -> tuple[bool, str]:
    """ช่วงราคา + ยอดขายของ Normal mode (commission ตรวจแยกที่ commission_gate_pass)"""
    f = NORMAL_FILTERS
    ok, why = everyday_use_gate(product)
    if not ok:
        return False, why
    min_price = _parse_min_price(product.price_range or "")
    if min_price is None:
        return False, "price_unknown"
    if not f["min_price"] <= min_price <= f["max_price"]:
        return False, "price_out_of_normal_range"
    if product.sales_count is None:
        return False, "sales_count_unknown"
    if product.sales_count < f["min_sales"]:
        return False, "sales_below_threshold"
    return True, ""


_MULTI_UNIT_RE = re.compile(r"(\d{1,3})\s*(?:ชิ้น|อัน|คู่|ชุด|pcs|pieces)|(?<![\w.])(?:x|×)\s*(\d{1,3})\b", re.IGNORECASE)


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

    min_units = int(risk_config.get("multi_unit_min", 0) or 0)
    if min_units:  # "เซ็ต 6 ชิ้น" / "x10 pcs" = หลายชิ้นซ้ำ gen ไม่นิ่ง (จำนวนผิด/ไม่สมมาตร)
        for m in _MULTI_UNIT_RE.finditer(text):
            n = int(m.group(1) or m.group(2))
            if n >= min_units:
                return "red", f"multi-unit '{m.group(0)}' — repeated items are unreliable in image_gen"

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


def first_sale_gate_pass(product: "Product") -> tuple[bool, str]:
    """ตรวจ hard filters สำหรับ First Sale mode
    คืน (passed: bool, reason: str)

    หมายเหตุ variant: ใช้ราคาต่ำสุด (min of price_range) เป็น conservative estimate;
    ถ้า product มีหลาย variant ให้ตรวจ variant ที่จะ promote จริงๆ ก่อน confirm
    """
    f = FIRST_SALE_FILTERS
    ok, why = everyday_use_gate(product)
    if not ok:
        return False, why
    min_price = _parse_min_price(product.price_range or "")
    if min_price is None:
        return False, "price_unknown"
    if min_price < f["min_price"]:
        return False, f"price_below_first_sale_min (min_price={min_price:.0f} < {f['min_price']:.0f})"
    if min_price > f["max_price"]:
        return False, f"price_above_first_sale_max (min_price={min_price:.0f} > {f['max_price']:.0f})"
    if not product.commission_rate:
        return False, "commission_rate_unknown"
    estimated = min_price * (product.commission_rate / 100.0)
    if estimated < f["min_commission_thb"]:
        return False, f"commission_below_first_sale_threshold (est={estimated:.1f} THB < {f['min_commission_thb']:.0f})"
    if product.rating is None:
        return False, "rating_unknown"
    if product.rating < f["min_rating"]:
        return False, f"rating_below_threshold ({product.rating} < {f['min_rating']})"
    if product.sales_count is None:
        return False, "sales_count_unknown"
    if product.sales_count < f["min_sales"]:
        return False, f"sales_below_threshold ({product.sales_count} < {f['min_sales']})"
    return True, ""


def score_product_first_sale(product: "Product") -> ScoredProduct:
    """คำนวณ score สำหรับ First Sale mode
    weights: price 35%, rating+review 30%, sales 20%, commission 15%
    rating bucket (30%): rating_score*0.7 + review_boost*0.3
      - rating_score: normalize 4.7-5.0
      - review_boost: log(review_count+1)/log(5001), cap ที่ 5000
    """
    import math

    f = FIRST_SALE_FILTERS
    min_price = _parse_min_price(product.price_range or "") or 0.0

    # Price score (0-100): ยิ่งถูกยิ่งดี — normalize จาก max→min ในช่วง 49-199
    price_range = f["max_price"] - f["min_price"]
    price_score = max(0.0, (f["max_price"] - min_price) / price_range) * 100

    # Rating+Review score (0-100): 70% จาก rating, 30% จาก log(review_count)
    rating = product.rating or 0.0
    rating_score = min(max((rating - 4.7) / 0.3, 0.0), 1.0) * 100
    review_count = product.review_count or 0
    review_boost = (math.log(review_count + 1) / math.log(5001)) * 100
    rating_score = rating_score * 0.7 + review_boost * 0.3

    # Sales score (0-100): normalize จาก 100-5000
    sales = product.sales_count or 0
    sales_score = min((sales - 100) / 4900.0, 1.0) * 100

    # Commission score (0-100): normalize จาก 5-50 THB
    comm_rate = product.commission_rate or 0.0
    estimated_comm = min_price * (comm_rate / 100.0)
    commission_score = min(max((estimated_comm - 5.0) / 45.0, 0.0), 1.0) * 100

    total = (
        WEIGHTS_FIRST_SALE["price"] * price_score
        + WEIGHTS_FIRST_SALE["rating"] * rating_score
        + WEIGHTS_FIRST_SALE["sales"] * sales_score
        + WEIGHTS_FIRST_SALE["commission"] * commission_score
    )

    breakdown = {
        "price": round(price_score, 1),
        "rating": round(rating_score, 1),
        "sales": round(sales_score, 1),
        "commission": round(commission_score, 1),
    }
    return ScoredProduct(product=product, score=round(total, 2), breakdown=breakdown)


def rank_products(
    products: list[Product],
    posted_item_ids: set[str] | None = None,
    top_n: int = 10,
    mode: str = "normal",
) -> list[ScoredProduct]:
    """Rank สินค้าตาม score — return top N
    mode: 'normal' (default) หรือ 'first_sale'
    """
    if mode == "first_sale":
        scored = [score_product_first_sale(p) for p in products]
    else:
        from scripts.performance import load_performance
        perf_data = load_performance()
        scored = [score_product(p, posted_item_ids, perf_data) for p in products]
    scored.sort(key=lambda s: s.score, reverse=True)
    return scored[:top_n]
