"""
prepare_assets — งาน deterministic ของ `pipeline.py prepare` ต่อ 1 สินค้า (0 AI tokens)

- ref-512.webp จากรูป listing (Pillow, max 512x512)
- affiliate link + Sub ID 4 field ผ่าน Shopee Affiliate GraphQL (cookie file)
- skeleton product.json / post.json / brief.json ตาม package schema
- queue state: บอกว่า package ถัดไปรอใคร (script / AI caption / AI brief / Codex / QA)
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import Image

from scripts.brief import BA_EDIT1_TEMPLATE, BRIEF_TEMPLATE, brief_layout, validate_brief
from scripts.caption_lint import lint_caption
from scripts.offer_evidence import link_problem
from scripts.pack_layout import LEGACY_IMAGE_NAMES, default_layout, gen_dir, image_names

REF_MAX = 512
REF_NAME = "ref-512.webp"
IMAGE_NAMES = LEGACY_IMAGE_NAMES  # legacy; ใช้ image_names(pack) เมื่อมี pack
DEFAULT_COOKIE_FILE = Path(".shopee_session.json")

_SHOP_ITEM_RES = (
    re.compile(r"i\.(\d+)\.(\d+)"),
    re.compile(r"/product/(\d+)/(\d+)"),
    re.compile(r"/opaanlp/(\d+)/(\d+)(?:[/?#]|$)"),
)


def make_ref_512(src: Path, dest: Path) -> Path:
    """ย่อรูปให้ด้านยาวไม่เกิน 512 (คง aspect ratio) แล้ว save เป็น webp — ลด input token ของ image_gen"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as img:
        img = img.convert("RGB")
        img.thumbnail((REF_MAX, REF_MAX))
        img.save(dest, "WEBP", quality=90)
    return dest


def shop_id_from_url(url: str, item_id: str) -> str:
    """ดึง shop_id จาก final URL ของ redirect (i.<shop>.<item> / product/<shop>/<item>)"""
    for pattern in _SHOP_ITEM_RES:
        m = pattern.search(url or "")
        if m and m.group(2) == str(item_id):
            return m.group(1)
    return ""


def generate_sub_id_link(
    item_id: str,
    shop_id: str,
    sub_fields: tuple[str, str, str, str],
    cookie_path: Path = DEFAULT_COOKIE_FILE,
) -> tuple[str | None, str]:
    """สร้าง short link พร้อม Sub ID ผ่าน GraphQL; คืน (link, reason) — link=None ถ้าทำไม่ได้"""
    if not cookie_path.exists():
        return None, "cookie_file_missing"
    if not shop_id:
        return None, "shop_id_unknown"
    try:
        import requests

        from scripts.batch_link import generate_link
    except (ImportError, SystemExit):
        return None, "requests_not_installed"
    cookies = json.loads(cookie_path.read_text(encoding="utf-8"))
    session = requests.Session()
    session.cookies.update(cookies)
    headers = {
        "Content-Type": "application/json",
        "Referer": "https://affiliate.shopee.co.th/offer/product_offer",
        "x-csrftoken": cookies.get("csrftoken", ""),
    }
    try:
        link = generate_link(session, headers, item_id, shop_id, *sub_fields)
    except Exception as exc:  # noqa: BLE001 — network/auth error -> ให้ STP export cookie ใหม่
        return None, f"gql_error: {type(exc).__name__}"
    if not link.startswith("https://"):
        return None, "gql_no_link (cookie หมดอายุ?)"
    return link, "ok"


def check_cookie(cookie_path: Path, probe: tuple[str, str] | None) -> tuple[bool, str]:
    """ตรวจว่า cookie ยังสร้าง link ได้ — ยิง GraphQL 1 ครั้งด้วยสินค้าที่เคยโพสต์ (สร้าง link อย่างเดียว ไม่นับเป็น click)"""
    if probe is None:
        return False, "no_probe_item (ยังไม่มี product.json ที่มี shop_id)"
    link, reason = generate_sub_id_link(probe[0], probe[1], ("STPPicks", "CookieCheck", probe[0], ""), cookie_path)
    return (True, "ok") if link else (False, reason)


def find_probe_item(roots: list[Path]) -> tuple[str, str] | None:
    """หา (item_id, shop_id) ล่าสุดจาก product.json ใน roots — ใช้เป็น probe ของ check_cookie"""
    for root in roots:
        if not root.exists():
            continue
        for pkg in sorted((p for p in root.iterdir() if p.is_dir()), reverse=True):
            try:
                data = json.loads((pkg / "product.json").read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            iid, sid = str(data.get("item_id", "")), str(data.get("shop_id", ""))
            if iid.isdigit() and sid.isdigit():
                return iid, sid
    return None


def write_skeleton(pkg: Path, pd: dict) -> None:
    """เขียน product.json / post.json / brief.json — ไม่ทับ caption/brief ที่ AI เขียนแล้ว"""
    product = dict(pd)
    try:   # pack ที่มี layout อยู่แล้วต้องไม่ถูกเปลี่ยน; pack ใหม่ใช้ default จาก config
        existing_layout = json.loads((pkg / "product.json").read_text(encoding="utf-8")).get("layout")
    except (OSError, ValueError):
        existing_layout = None
    product["layout"] = existing_layout or product.get("layout") or default_layout()
    product.setdefault("product_name", pd.get("name", ""))
    product.setdefault("target_post_slot", pd.get("target_post_time", ""))
    if (pkg / "original" / REF_NAME).exists():
        product["listing_reference_img_path"] = f"original/{REF_NAME}"
    urls = pd.get("image_urls") or []
    if urls:
        product["listing_reference_img_url"] = urls[0]
    (pkg / "product.json").write_text(json.dumps(product, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    post_path = pkg / "post.json"
    old_post = json.loads(post_path.read_text(encoding="utf-8")) if post_path.exists() else {}
    post = {
        "package_type": "production_qa_pending",
        "publish_allowed": False,
        "item_id": product.get("item_id", ""),
        "product_name": product["product_name"],
        "affiliate_link": product.get("affiliate_link", ""),
        "sub_id": product.get("sub_id", ""),
        "target_post_date": product.get("target_post_date", ""),
        "target_post_slot": product.get("target_post_slot", ""),
        "caption": old_post.get("caption", ""),
        "image_paths": [f"annotated/{n}" for n in image_names(pkg)],
        "image_callouts": old_post.get("image_callouts", {}),
        "status": old_post.get("status", "caption_brief_pending"),
    }
    post_path.write_text(json.dumps(post, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    brief_path = pkg / "brief.json"
    if not brief_path.exists():
        from scripts.room_plates import room_for_type
        template = dict(BA_EDIT1_TEMPLATE if product["layout"] == "ba-v1" else BRIEF_TEMPLATE, room=room_for_type(product.get("product_type", "")))  # AI แก้ได้ถ้า mapping ไม่เหมาะ
        brief_path.write_text(json.dumps(template, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def offer_live_ok(product: dict) -> bool:
    """ใช้ตัวตรวจร่วมกับ gen_images และ qa --require-live (scripts/offer_evidence.py)"""
    from scripts.offer_evidence import offer_problems
    return not offer_problems(product)


def record_offer_check(pkg: Path, *, mode: str, variant: str, variant_price: float, in_stock: bool,
                       commission_rate: float) -> dict:
    """STP ตรวจ offer สดแล้วบันทึกหลักฐานลง product.json; ค่าคอมต่อออเดอร์คำนวณจากราคา x อัตราคอมสด"""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from scripts.offer_evidence import MODES
    if mode not in MODES:
        raise ValueError(f"mode ต้องเป็น {MODES}")
    path = Path(pkg) / "product.json"
    product = json.loads(path.read_text(encoding="utf-8"))
    if product.get("selection_mode") not in (None, "", mode):
        raise ValueError(f"package นี้เลือกด้วย mode {product['selection_mode']} ไม่ตรงกับ {mode}")
    if not variant.strip():
        raise ValueError("ต้องระบุ variant ที่จะโปรโมต")
    now = datetime.now(ZoneInfo("Asia/Bangkok")).isoformat()
    iid = str(product.get("item_id", ""))
    product["selection_mode"] = mode
    product["offer_live_check"] = {"verified": bool(in_stock), "checked_at": now, "item_id": iid,
                                   "variant": variant, "price": variant_price, "in_stock": bool(in_stock)}
    product["social_commission_live_check"] = {"verified": commission_rate > 0, "checked_at": now, "item_id": iid,
                                               "variant": variant, "rate": commission_rate}
    product["commission_estimate_at_offer_display_price_thb"] = round(variant_price * commission_rate / 100.0, 2)
    path.write_text(json.dumps(product, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return product


def queue_state(pkg: Path) -> dict:
    """สถานะ package + next action (คนแรกที่ต้องลงมือ) — ไม่มี state แยก คำนวณจากไฟล์จริงทุกครั้ง"""
    def _json(name: str) -> dict:
        try:
            return json.loads((pkg / name).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    product = _json("product.json")
    dest = product.get("affiliate_link_destination_check") or {}
    caption_path = pkg / "caption.txt"
    caption_ok = caption_path.exists() and not lint_caption(
        caption_path.read_text(encoding="utf-8").rstrip("\r\n"), product.get("affiliate_link")
    )
    brief = _json("brief.json")
    gen = gen_dir(pkg)
    names = image_names(pkg)
    checks = {
        "ref_512": (pkg / "original" / REF_NAME).exists(),
        "sub_id_link": product.get("affiliate_link_status") == "sub_id_link_ok" and link_problem(product) is None,
        "caption": caption_ok,
        "brief": (pkg / "image-generation.md").exists() and bool(brief) and not validate_brief(brief, product.get("product_type", ""), brief_layout(brief, product)),
        "offer_live": offer_live_ok(product) or all((gen / n).exists() for n in names),
        "images": all((gen / n).exists() for n in names),
    }
    owners = {
        "ref_512": "script/STP (ดาวน์โหลดรูป listing ไม่ได้)",
        "sub_id_link": "STP (export cookie ใหม่) แล้วรัน prepare ซ้ำ",
        "caption": "AI: เขียน caption.txt แล้ว `pipeline.py lint-caption --sync`",
        "brief": "AI: เติม brief.json แล้ว `pipeline.py render-brief`",
        "offer_live": "STP: ตรวจ offer สด + mode (ราคา variant/สต็อก/คอม) แล้วรัน `pipeline.py offer-verify --package <pack> --mode ...`",
        "images": "Codex: image_gen ตาม image-generation.md",
    }
    next_step = next((k for k, ok in checks.items() if not ok), None)
    return {
        "package": str(pkg),
        "checks": checks,
        "next": owners[next_step] if next_step else "AI: visual QA + callout แล้ว overlay",
    }
