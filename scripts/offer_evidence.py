"""offer_evidence — ตัวตรวจหลักฐาน offer + ลิงก์ร่วม (queue, gen_images, qa --require-live)

เกณฑ์ราคา/คอมมาจาก scripts/product_select.py (policy เดียวกับตอนคัดสินค้า) ตาม selection_mode ของ package
ไม่มี selection_mode = ตรวจไม่ได้ (ไม่ fallback เป็น normal); หลักฐานต้องเป็นของวันนี้ตามเวลา Asia/Bangkok
"""

from __future__ import annotations

from datetime import date, datetime
from urllib.parse import unquote
from zoneinfo import ZoneInfo

from scripts.product_select import (
    FIRST_SALE_FILTERS,
    MIN_COMMISSION_THB,
    MIN_COMMISSION_THB_FIRST_SALE,
    NORMAL_FILTERS,
)

TZ = ZoneInfo("Asia/Bangkok")
MODES = ("normal", "first_sale")


def policy(mode: str) -> dict | None:
    """(ราคาต่ำสุด, ราคาสูงสุด, ค่าคอมต่ำสุดต่อออเดอร์) ของโหมด; None ถ้าไม่รู้จักโหมด"""
    if mode == "first_sale":
        return {"min_price": FIRST_SALE_FILTERS["min_price"], "max_price": FIRST_SALE_FILTERS["max_price"],
                "min_commission_thb": MIN_COMMISSION_THB_FIRST_SALE}
    if mode == "normal":
        return {"min_price": NORMAL_FILTERS["min_price"], "max_price": NORMAL_FILTERS["max_price"],
                "min_commission_thb": MIN_COMMISSION_THB}
    return None


def _today_ok(check: dict, today: date) -> bool:
    try:
        at = datetime.fromisoformat(str(check.get("checked_at")))
    except ValueError:
        return False
    return at.tzinfo is not None and at.astimezone(TZ).date() == today


def _num(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def link_problem(product: dict) -> str | None:
    """ลิงก์ต้องปลายทาง item เดียวกัน และยืนยัน Sub ID แล้ว; matched=true อย่างเดียวไม่พอ
    รูปแบบเดียวที่ prepare กับ QA อ่านตรงกัน: matched=true + (sub_id_match=true หรือ sub_id อยู่ใน final_url)
    หรือ legacy checked=true + item_id_match=true + sub_id_match=true"""
    dest = product.get("affiliate_link_destination_check")
    if not isinstance(dest, dict):
        return "no destination check"
    item_ok = dest.get("matched") is True or (dest.get("checked") is True and dest.get("item_id_match") is True)
    if not _today_ok(dest, datetime.now(TZ).date()):
        return "destination check is not from today"
    if not item_ok:
        return dest.get("error") or f"item mismatch found={dest.get('found_item_id', '?')!r}"
    sub = str(product.get("sub_id", "")).strip("-")
    in_url = bool(sub) and sub in unquote(str(dest.get("final_url", "")))
    if dest.get("sub_id_match") is not True and not in_url:
        return "sub id not verified"
    return None


def offer_problems(product: dict, today: date | None = None) -> list[tuple[str, str]]:
    """คืน [(code, detail)] ที่ทำให้ offer ยังเริ่มสร้างรูป/ผ่าน Live QA ไม่ได้; ว่าง = ผ่าน"""
    today = today or datetime.now(TZ).date()
    out: list[tuple[str, str]] = []
    iid = str(product.get("item_id", ""))
    mode = product.get("selection_mode")
    pol = policy(mode) if isinstance(mode, str) else None
    if pol is None:
        out.append(("SELECTION_MODE_MISSING", "product.json:selection_mode ต้องเป็น normal หรือ first_sale"))
    offer = product.get("offer_live_check")
    comm = product.get("social_commission_live_check")
    if not isinstance(offer, dict) or offer.get("verified") is not True or not _today_ok(offer, today) \
            or str(offer.get("item_id", "")) != iid:
        out.append(("OFFER_UNVERIFIED", "requires same-day verified item evidence"))
    else:
        if offer.get("in_stock") is not True:
            out.append(("OFFER_OUT_OF_STOCK", "in_stock must be true"))
        if not str(offer.get("variant", "")).strip():
            out.append(("VARIANT_MISSING", "offer_live_check.variant"))
    if not isinstance(comm, dict) or comm.get("verified") is not True or not _today_ok(comm, today) \
            or str(comm.get("item_id", "")) != iid:
        out.append(("COMMISSION_UNVERIFIED", "requires same-day verified item evidence"))
    price = _num(offer.get("price")) if isinstance(offer, dict) else None
    rate = _num(comm.get("rate")) if isinstance(comm, dict) else None
    if isinstance(offer, dict) and isinstance(comm, dict) and offer.get("variant") != comm.get("variant"):
        out.append(("VARIANT_MISMATCH", "offer and commission evidence are for different variants"))
    if pol is not None and price is not None and rate is not None:
        if not pol["min_price"] <= price <= pol["max_price"]:
            out.append(("PRICE_GATE_FAILED", f"{price:g} outside {pol['min_price']:.0f}-{pol['max_price']:.0f} ({mode})"))
        est = price * rate / 100.0
        if est < pol["min_commission_thb"]:
            out.append(("COMMISSION_GATE_FAILED", f"{est:.2f} < {pol['min_commission_thb']:.0f} THB ({mode})"))
    elif pol is not None and (price is None or rate is None):
        out.append(("OFFER_UNVERIFIED", "price/rate missing in live evidence"))
    lp = link_problem(product)
    if lp:
        out.append(("LINK_UNVERIFIED", lp))
    return out
