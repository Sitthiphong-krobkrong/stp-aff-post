

class TestBaCaptionLint:
    GOOD = ("เสื้อผ้ากองมุมห้อง เห็นทีไรก็เบื่อ\n\nเลยลองตะกร้าผ้ามีฝาตัวนี้ เปิดฝาโยนผ้าลงไปได้\n\n"
            "มุมเดิม แต่พื้นโล่งขึ้น\n\nใครมีผ้ากองมุมห้อง ลองดู\n\n#STPPicks #ShopeeAffiliate #จัดบ้าน\n\nพิกัดสินค้า: https://x")

    FREE = ("เปิดก็แดด ปิดก็มืด บ้านใครเป็นแบบนี้บ้าง\n\nมู่ลี่ปรับใบได้ หมุนแท่งแดดก็หลบ\n\n"
            "แดดไม่ส่องโซฟา ห้องไม่มืด\n\n#STPPicks #ShopeeAffiliate #มู่ลี่\n\nพิกัดสินค้า: https://x")

    def test_good_passes_and_old_formula_not_required(self):
        from scripts.caption_lint import lint_ba
        assert lint_ba(self.GOOD)[0] == []
        assert lint_ba(self.FREE)[0] == []   # ไม่มี "เลยลอง...ตัวนี้" และไม่มี "...เดิม...แต่..." ต้องผ่าน

    def test_emoji_bullet_image_ref_still_fail(self):
        from scripts.caption_lint import lint_ba
        codes = {c for c, _ in lint_ba(self.GOOD + " ✨ ดูรูปแรก")[0]}
        assert {"BA_EMOJI", "BA_IMAGE_REF"} <= codes
        assert "BA_BULLET" in {c for c, _ in lint_ba(self.GOOD + "\n• จุดเด่น")[0]}

    def test_banned_phrase_and_exact_price(self):
        from scripts.caption_lint import lint_caption
        link = "https://x"
        base = "เปิดก็แดด ปิดก็มืด บ้านใครเป็นแบบนี้บ้าง\n\nมู่ลี่ปรับใบได้\nหมุนแท่งแดดก็หลบ\n\n#STPPicks #ShopeeAffiliate #มู่ลี่\nพิกัดสินค้า: " + link
        assert lint_caption(base, link) == []
        codes = {c for c, _ in lint_caption(base.replace("มู่ลี่ปรับใบได้", "ร้านระบุว่าปรับใบได้"), link)}
        assert "BANNED_PHRASE" in codes
        assert "PRICE_EXACT" in {c for c, _ in lint_caption(base.replace("มู่ลี่ปรับใบได้", "ราคา 199 บาท"), link)}
        assert "PRICE_EXACT" not in {c for c, _ in lint_caption(base.replace("มู่ลี่ปรับใบได้", "ราคาหลักร้อย"), link)}


class TestHookEqualsLine1:
    def _pack(self, tmp_path, hook):
        import json
        (tmp_path / "product.json").write_text(json.dumps({"layout": "ba-v1", "affiliate_link": "https://x"}), encoding="utf-8")
        (tmp_path / "brief.json").write_text(json.dumps({"hook": hook}), encoding="utf-8")
        (tmp_path / "caption.txt").write_text(TestBaCaptionLint.FREE, encoding="utf-8")
        return tmp_path

    def test_match_and_mismatch(self, tmp_path):
        from scripts.caption_lint import lint_package
        ok = lint_package(self._pack(tmp_path, "เปิดก็แดด ปิดก็มืด บ้านใครเป็นแบบนี้บ้าง"))
        assert "HOOK_LINE1_MISMATCH" not in {e[0] for e in ok["errors"]}
        bad = lint_package(self._pack(tmp_path, "ผ้ากองข้างเตียงทุกเย็น"))
        assert "HOOK_LINE1_MISMATCH" in {e[0] for e in bad["errors"]}

    def test_no_brief_hook_skips_check(self, tmp_path):
        from scripts.caption_lint import lint_package
        res = lint_package(self._pack(tmp_path, ""))
        assert "HOOK_LINE1_MISMATCH" not in {e[0] for e in res["errors"]}
