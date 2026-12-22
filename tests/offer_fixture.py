"""fixture หลักฐาน offer/ลิงก์ที่ครบ (ของวันนี้ ตามเวลา Asia/Bangkok) สำหรับเทสต์ gate"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

from scripts import release_gate

TZ = ZoneInfo("Asia/Bangkok")


def ok_words(pack) -> None:
    """บันทึก STP OK คำ (เงื่อนไขก่อน gen รูป)"""
    release_gate.approve_words(Path(pack), ["หนึ่ง สอง", "สาม สี่", "ห้า หก", "เจ็ด แปด"])


def valid_product(item_id="111222333", mode="first_sale", price=129.0, rate=5.0, variant="สีดำ", **over) -> dict:
    now = datetime.now(TZ).isoformat()
    p = {
        "item_id": item_id, "sub_id": f"STPPicks-Box-{item_id}-FB20261215---", "selection_mode": mode,
        "affiliate_link_status": "sub_id_link_ok",
        "affiliate_link_destination_check": {"matched": True, "sub_id_match": True, "item_id": item_id, "checked_at": now},
        "offer_live_check": {"verified": True, "checked_at": now, "item_id": item_id, "variant": variant,
                             "price": price, "in_stock": True},
        "social_commission_live_check": {"verified": True, "checked_at": now, "item_id": item_id,
                                         "variant": variant, "rate": rate},
    }
    p.update(over)
    return p


def yesterday_iso() -> str:
    return (datetime.now(TZ) - timedelta(days=1)).isoformat()
