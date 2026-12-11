"""prewrite: export request, ตรวจ result, apply caption/brief ลง pack"""
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from scripts import prewrite

LINK = "https://s.shopee.co.th/abc"
HASH = "#STPPicks #ShopeeAffiliate #ของใช้ในบ้าน"


def _cap(hook: str) -> str:
    return (f"{hook}\n\nชั้นวางของพับได้ ช่วยเก็บของให้เป็นระเบียบ\n\n✨ จุดเด่น\n• พับเก็บได้\n• วางได้หลายชั้น\n\n"
            f"เหมาะกับมุมห้องที่ของเริ่มล้น\n\nบอกต่อเผื่อใครเจอเรื่องเดียวกัน\n\n{HASH}\n\nพิกัดสินค้า: {{LINK}}")


def _brief() -> dict:
    return {"product": "white folding shelf", "scene": "against the wall beside the sofa",
            "grounding": "light grey tile floor", "shots": {
                "hero": "full shelf with two baskets", "close_up": "joint detail",
                "wide_angle": "shelf in the room", "context": "hand pulling a basket out"}}


def _result(item="111") -> dict:
    return {"item_id": item, "captions": {
        "A": _cap("ตอนเช้ารีบออกจากบ้าน แล้วหาของไม่เจอทุกที"),
        "B": _cap("เคยไหม ของเริ่มล้นมุมห้องจนไม่มีที่วาง")}, "brief": _brief(), "notes": ""}


def _mk_pack(root: Path, name="2026-12-20_1200-shelf", **extra) -> Path:
    pack = root / "ready-to-post" / name
    (pack / "original").mkdir(parents=True)
    Image.new("RGB", (64, 64), "white").save(pack / "original" / "ref-512.webp", "WEBP")
    product = {"item_id": "111", "name": "shelf", "product_type": "organizer", "affiliate_link": LINK,
               "ab_variant": "B", "target_post_date": "2026-12-20", "target_post_time": "12:00", **extra}
    (pack / "product.json").write_text(json.dumps(product), encoding="utf-8")
    (pack / "post.json").write_text(json.dumps({"caption": ""}), encoding="utf-8")
    return pack


class PrewriteTests(unittest.TestCase):
    def test_export_lists_pending_and_writes_ref(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "output"
            _mk_pack(root)
            out = Path(t) / "bundle"
            prewrite.export(root, out)
            req = json.loads((out / "2026-12-20_1200-shelf" / "request.json").read_text(encoding="utf-8"))
            self.assertEqual(req["needs"], ["caption", "brief"])
            self.assertEqual(req["room"], "bedroom")
            self.assertTrue(req["zones"])
            self.assertTrue((out / "2026-12-20_1200-shelf" / "ref.jpg").exists())

    def test_check_result_ok_and_item_mismatch(self):
        product = {"item_id": "111", "product_type": "organizer", "affiliate_link": LINK}
        self.assertEqual(prewrite.check_result(_result(), product), [])
        self.assertTrue(any("item_id" in e for e in prewrite.check_result(_result("999"), product)))

    def test_check_result_same_hook_rejected(self):
        r = _result()
        r["captions"]["B"] = r["captions"]["A"]
        errs = prewrite.check_result(r, {"item_id": "111", "product_type": "organizer", "affiliate_link": LINK})
        self.assertTrue(any("ซ้ำกัน" in e for e in errs))

    def test_check_result_lint_error_surfaces(self):
        r = _result()
        r["captions"]["A"] = r["captions"]["A"].replace("ตอนเช้า", "แนะนำ")
        errs = prewrite.check_result(r, {"item_id": "111", "product_type": "organizer", "affiliate_link": LINK})
        self.assertTrue(any("HOOK_GENERIC" in e for e in errs))

    def test_apply_picks_variant_and_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "output"
            pack = _mk_pack(root)
            bundle = Path(t) / "bundle"
            (bundle / pack.name).mkdir(parents=True)
            (bundle / pack.name / "result.json").write_text(json.dumps(_result()), encoding="utf-8")
            res = prewrite.apply(root, bundle)
            self.assertTrue(res[0]["ok"], res)
            cap = (pack / "caption.txt").read_text(encoding="utf-8")
            self.assertTrue(cap.startswith("เคยไหม"))  # ab_variant = B
            self.assertTrue(cap.rstrip().endswith(f"พิกัดสินค้า: {LINK}"))
            self.assertTrue((pack / "caption.A.txt").exists())
            self.assertTrue((pack / "image-generation.md").exists())
            (pack / "caption.txt").write_text("แก้มือ\n", encoding="utf-8")
            prewrite.apply(root, bundle)
            self.assertEqual((pack / "caption.txt").read_text(encoding="utf-8"), "แก้มือ\n")
            self.assertEqual(prewrite.pending_packs(root), [])

    def test_apply_rejects_invalid_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "output"
            pack = _mk_pack(root)
            bundle = Path(t) / "bundle"
            (bundle / pack.name).mkdir(parents=True)
            bad = _result()
            bad["brief"]["shots"]["hero"] = ""
            (bundle / pack.name / "result.json").write_text(json.dumps(bad), encoding="utf-8")
            res = prewrite.apply(root, bundle)
            self.assertFalse(res[0]["ok"])
            self.assertFalse((pack / "caption.txt").exists())


if __name__ == "__main__":
    unittest.main()
