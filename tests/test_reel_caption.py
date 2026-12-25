"""reel_caption: format + lint ของ Reel (-V) / Shopee Video (CAPTION/SEARCH/LINK) + gate -V ใน doctor"""
import json
from datetime import date
from pathlib import Path
from typing import ClassVar

from scripts import doctor
from scripts.reel_caption import (
    LINK_V_PLACEHOLDER,
    build_reel_caption,
    build_shopee_caption,
    is_reel_pack,
    lint_pack,
    lint_reel_caption,
    lint_shopee_caption,
    parse_shopee_caption,
    reel_link_problem,
)

HOOK = "เปิดก็แดด ปิดก็มืด บ้านใครเป็นแบบนี้บ้าง"
PHOTO = "https://s.shopee.co.th/photoA"
VLINK = "https://s.shopee.co.th/videoV"
FB = f"{HOOK}\n\nมู่ลี่ปรับใบได้ หมุนแท่งแดดก็หลบ\n\nแดดไม่ส่องโซฟา ห้องไม่มืด\n\n#STPPicks #มู่ลี่ #แต่งบ้าน #ShopeeAffiliate\n\nพิกัดสินค้า: {PHOTO}"
PRODUCT = {"item_id": "29462731626", "shop_id": "1367217702", "name": "มู่ลี่หน้าต่าง PVC ปรับใบได้",
           "product_name": "มู่ลี่หน้าต่าง PVC ปรับใบได้", "affiliate_link": PHOTO}


def codes(errs):
    return {c for c, _ in errs}


class TestReelCaption:
    def test_built_caption_passes_lint_with_vlink(self):
        text = build_reel_caption(FB, VLINK)
        assert text.startswith(HOOK) and text.rstrip().endswith(VLINK)
        assert "ShopeeAffiliate" not in text
        assert lint_reel_caption(text, HOOK, VLINK, PHOTO) == []

    def test_placeholder_is_pending_not_invented(self):
        text = build_reel_caption(FB, "")
        assert LINK_V_PLACEHOLDER in text
        assert codes(lint_reel_caption(text, HOOK, "", PHOTO)) == {"REEL_LINK_PENDING"}

    def test_rejects_photo_link_wrong_hook_emoji_price(self):
        text = build_reel_caption(FB, VLINK)
        assert "REEL_LINK_IS_PHOTO" in codes(lint_reel_caption(text.replace(VLINK, PHOTO), HOOK, VLINK, PHOTO))
        assert "REEL_HOOK_MISMATCH" in codes(lint_reel_caption(text, "ผ้ากองข้างเตียงทุกเย็น", VLINK, PHOTO))
        assert "REEL_EMOJI" in codes(lint_reel_caption(text.replace("หมุนแท่งแดดก็หลบ", "หมุนแท่งแดดก็หลบ ✨"), HOOK, VLINK, PHOTO))
        assert "REEL_PRICE_EXACT" in codes(lint_reel_caption(text.replace("หมุนแท่งแดดก็หลบ", "ราคา 199 บาท"), HOOK, VLINK, PHOTO))
        assert "REEL_BANNED_PHRASE" in codes(lint_reel_caption(text.replace("หมุนแท่งแดดก็หลบ", "ร้านระบุว่าดี"), HOOK, VLINK, PHOTO))

    def test_structure_errors(self):
        no_tags = f"{HOOK}\n\nมู่ลี่ปรับใบได้\n\nพิกัดสินค้า: {VLINK}\n"
        assert "REEL_HASHTAG_LINE" in codes(lint_reel_caption(no_tags, HOOK, VLINK))
        two_detail = f"{HOOK}\n\nบรรทัดหนึ่ง\n\nบรรทัดสอง\n\n#STPPicks #a #b\n\nพิกัดสินค้า: {VLINK}\n"
        assert "REEL_DETAIL_LINES" in codes(lint_reel_caption(two_detail, HOOK, VLINK))
        no_cta = f"{HOOK}\n\nมู่ลี่ปรับใบได้\n\n#STPPicks #a #b\n"
        assert "REEL_CTA_LAST_INVALID" in codes(lint_reel_caption(no_cta, HOOK, VLINK))


class TestShopeeCaption:
    def test_generator_outputs_three_sections(self):
        text = build_shopee_caption(FB, PRODUCT)
        parts = parse_shopee_caption(text)
        assert set(parts) == {"CAPTION", "SEARCH", "LINK"}
        assert parts["SEARCH"] == PRODUCT["name"]
        assert parts["LINK"] == "https://shopee.co.th/product/1367217702/29462731626"
        assert "ShopeeAffiliate" not in parts["CAPTION"] and parts["CAPTION"].startswith(HOOK)
        assert lint_shopee_caption(text, HOOK, PRODUCT) == []

    def test_inline_label_format_accepted(self):
        text = f"CAPTION: {HOOK} #STPPicks #มู่ลี่\nSEARCH: {PRODUCT['name']}\nLINK: https://shopee.co.th/product/1367217702/29462731626\n"
        assert lint_shopee_caption(text, HOOK, PRODUCT) == []

    def test_errors(self):
        good = build_shopee_caption(FB, PRODUCT)
        assert "SHOPEE_SECTION_MISSING" in codes(lint_shopee_caption(good.split("LINK:")[0], HOOK, PRODUCT))
        assert "SHOPEE_LINK_AFFILIATE" in codes(lint_shopee_caption(good.replace("https://shopee.co.th/product/1367217702/29462731626", PHOTO), HOOK, PRODUCT))
        assert "SHOPEE_LINK_ITEM_MISMATCH" in codes(lint_shopee_caption(good.replace("29462731626", "111"), HOOK, PRODUCT))
        assert "SHOPEE_SEARCH_NOT_LISTING" in codes(lint_shopee_caption(good.replace(PRODUCT["name"], "ชื่ออื่น"), HOOK, PRODUCT))
        assert "SHOPEE_HASHTAG_AFFILIATE" in codes(lint_shopee_caption(good.replace("#STPPicks", "#STPPicks #ShopeeAffiliate"), HOOK, PRODUCT))
        assert "SHOPEE_HOOK_MISMATCH" in codes(lint_shopee_caption(good, "ผ้ากองข้างเตียงทุกเย็น", PRODUCT))


def _make_pack(root: Path, name: str, product: dict, kit: dict | None = None) -> Path:
    pack = root / "output" / "scheduled" / name
    pack.mkdir(parents=True)
    (pack / "product.json").write_text(json.dumps(product), encoding="utf-8")
    (pack / "post.json").write_text(json.dumps({"item_id": product["item_id"], "affiliate_link": PHOTO, "caption": FB}), encoding="utf-8")
    (pack / "caption.txt").write_text(FB, encoding="utf-8")
    for fname, text in (kit or {}).items():
        (pack / "reel-kit").mkdir(exist_ok=True)
        (pack / "reel-kit" / fname).write_text(text, encoding="utf-8")
    return pack


class TestReelGate:
    BASE: ClassVar[dict] = {**PRODUCT, "sub_id": "STPPicks-Blind-29462731626-FB20261225-A"}

    def test_non_reel_pack_unaffected(self, tmp_path):
        pack = _make_pack(tmp_path, "2026-12-25_1200-x", self.BASE)
        assert not is_reel_pack(pack) and reel_link_problem(pack) is None

    def test_marked_pack_blocked_without_vlink_or_with_placeholder(self, tmp_path):
        p1 = _make_pack(tmp_path, "2026-12-25_1200-a", {**self.BASE, "reel_planned": True})
        assert "ว่าง" in reel_link_problem(p1)
        p2 = _make_pack(tmp_path, "2026-12-25_1930-b", {**self.BASE, "item_id": "2", "video_affiliate_link": VLINK},
                        {"reel-caption.txt": build_reel_caption(FB, "")})
        assert LINK_V_PLACEHOLDER in reel_link_problem(p2)
        p3 = _make_pack(tmp_path, "2026-12-26_1200-c", {**self.BASE, "item_id": "3", "video_affiliate_link": VLINK},
                        {"reel-caption.txt": build_reel_caption(FB, VLINK)})
        assert reel_link_problem(p3) is None

    def test_lint_pack_reads_reel_kit(self, tmp_path):
        pack = _make_pack(tmp_path, "2026-12-25_1200-a", {**self.BASE, "video_affiliate_link": VLINK},
                          {"reel-caption.txt": build_reel_caption(FB, VLINK), "shopee-caption.txt": build_shopee_caption(FB, self.BASE)})
        assert lint_pack(pack)["ok"]

    def test_doctor_fails_marked_pack_only(self, tmp_path):
        _make_pack(tmp_path, "2026-12-25_1200-plain", self.BASE)
        _make_pack(tmp_path, "2026-12-25_1930-reel", {**self.BASE, "item_id": "29462731627", "reel_planned": True,
                   "sub_id": "STPPicks-Blind-29462731627-FB20261225-B"})
        findings = doctor.validate_queue(tmp_path, today=date(2026, 12, 22))
        video = [f.msg for f in findings if f.area == "video"]
        assert len(video) == 1 and "2026-12-25_1930-reel" in video[0]
