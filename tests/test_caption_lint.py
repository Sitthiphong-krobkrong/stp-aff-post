

class TestBaCaptionLint:
    GOOD = ("เสื้อผ้ากองมุมห้อง เห็นทีไรก็เบื่อ\n\nเลยลองตะกร้าผ้ามีฝาตัวนี้ เปิดฝาโยนผ้าลงไปได้\n\n"
            "มุมเดิม แต่พื้นโล่งขึ้น\n\nใครมีผ้ากองมุมห้อง ลองดู\n\n#STPPicks #ShopeeAffiliate #จัดบ้าน\n\nพิกัดสินค้า: https://x")

    def test_good_passes_and_bad_shapes_fail(self):
        from scripts.caption_lint import lint_ba
        assert lint_ba(self.GOOD)[0] == []
        codes = {c for c, _ in lint_ba(self.GOOD.replace("เลยลอง", "ลอง") + " ✨ ดูรูปแรก")[0]}
        assert {"BA_BODY_SHAPE", "BA_EMOJI", "BA_IMAGE_REF"} <= codes
