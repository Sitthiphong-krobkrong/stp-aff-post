"""Build Shopee Sub IDs for one Facebook post — 4-field advanced format."""

import re
from zoneinfo import ZoneInfo
from datetime import date, datetime


def _pascal(product_type: str) -> str:
    """Convert product_type (snake_case or slug) to PascalCase alphanumeric token."""
    token = "".join(
        w.capitalize()
        for w in product_type.replace("-", "_").split("_")
        if w.isascii() and w.isalnum()
    )
    return token[:40]  # Shopee limit per field


def generate_sub_id_fields(
    product_type: str, item_id: str, *, post_date: date
) -> tuple[str, str, str, str]:
    """Return (sub1, sub2, sub3, sub4) for Shopee advanced link form.

    sub1 = STPPicks        (campaign)
    sub2 = VegetableSlicer (product type, human-readable)
    sub3 = 26235515484     (item_id, machine-trackable)
    sub4 = FB20261213      (channel + date)

    Report display: STPPicks-VegetableSlicer-26235515484-FB20261213---
    """
    slug = _pascal(product_type)
    if not slug:
        raise ValueError(f"product_type '{product_type}' produced empty slug")
    if not item_id or not str(item_id).strip():
        raise ValueError("item_id is required")
    channel_date = f"FB{post_date:%Y%m%d}"
    return "STPPicks", slug, str(item_id).strip(), channel_date


def generate_sub_id(
    product_type: str, item_id: str, *, now: datetime | None = None
) -> str:
    """Return report display form (fields joined by '-')."""
    fields = generate_sub_id_fields(
        product_type, item_id, post_date=(now or datetime.now(ZoneInfo("Asia/Bangkok")).replace(tzinfo=None)).date()
    )
    return "-".join(fields)


# Sub ID ที่ใช้ได้ตอนโพสต์: STPPicks-<Type>-<item_id>-FB<yyyymmdd>[-A|-B] หรือ v1 (field ท้ายว่างได้) — ต้องมี item ID เสมอ
# ไม่งั้น click report ผูกกับสินค้าไม่ได้ (เคยผูกได้ 76 จาก 168 คลิก)
# รับ v1 (STPPicks-<item_id>FB<date>) ที่ pack ปัจจุบันใช้อยู่ด้วย เพราะ import_performance parse item ID ได้
_POST_SUB_ID_RE = re.compile(r"^STPPicks-(?:[A-Za-z0-9]+-(\d{8,})-|(\d{8,}))FB\d{8}(?:-([ABV]))?-*$")


def sub_id_problem(sub_id: str, item_id: str, *, video: bool = False) -> str | None:
    """คืนเหตุผลถ้า sub_id ใช้โพสต์ไม่ได้ (ไม่มี item ID / ไม่ตรงกับ item_id ของ pack); None = ผ่าน
    video=False: โพสต์รูป (ห้ามลงท้าย -V — ไม่งั้นยอดรูปไปปนช่อง Reels)
    video=True: Reels ต้องลงท้าย -V เท่านั้น"""
    m = _POST_SUB_ID_RE.match((sub_id or "").strip())
    if not m:
        return "รูปแบบต้องเป็น STPPicks-<Type>-<item_id>-FB<yyyymmdd>" + ("-V" if video else "[-A|-B]")
    if video and m.group(3) != "V":
        return "Sub ID ของ Reels ต้องลงท้าย -V"
    if not video and m.group(3) == "V":
        return "Sub ID ของโพสต์รูปห้ามลงท้าย -V (เป็นช่อง Reels)"
    found = m.group(1) or m.group(2)
    if found != str(item_id).strip():
        return f"item ID ใน Sub ID ({found}) ไม่ตรงกับ item_id ของ pack ({item_id})"
    return None
