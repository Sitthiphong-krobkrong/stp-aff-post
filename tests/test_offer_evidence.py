"""integration: เกณฑ์เดียวกันก่อนสร้างรูป (queue/gen_images) และ Live QA (qa_assemble._check_live)"""
import json
import tempfile
import unittest
from pathlib import Path

from offer_fixture import ok_words, valid_product, yesterday_iso

from scripts import gen_images, prepare_assets, qa_assemble
from scripts.offer_evidence import offer_problems


def _gen_blocked(product: dict | None) -> list[str]:
    """รัน gen_images.build_all_prompts กับ pack ชั่วคราว; คืน error code (ว่าง = ไม่ถูกบล็อก)"""
    with tempfile.TemporaryDirectory() as d:
        pkg = Path(d)
        ok_words(pkg)
        body = "".join(f"### {n}\n\n```text\np {n}\n```\n\n" for n in gen_images.CANONICAL_NAMES)
        (pkg / "image-generation.md").write_text("# B\n\n## Final prompts\n\n" + body, encoding="utf-8")
        if product is not None:
            (pkg / "product.json").write_text(json.dumps(product), encoding="utf-8")
        out = gen_images.build_all_prompts({"products": [{"item_id": "111222333", "output_dir": d}]})
        return [o["error"] for o in out if "error" in o]


def _qa_codes(product: dict) -> set[str]:
    errors: list[dict] = []
    qa_assemble._check_live(product, errors, product["item_id"])
    return {e["code"] for e in errors}


def _queue_offer_ok(product: dict) -> bool:
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "product.json").write_text(json.dumps(product), encoding="utf-8")
        return prepare_assets.queue_state(Path(d))["checks"]["offer_live"]


class FirstSalePassTest(unittest.TestCase):
    def test_129_baht_5_percent_passes_before_images_and_live_qa(self):
        p = valid_product(price=129.0, rate=5.0)  # 6.45 THB >= first_sale 5 THB
        self.assertEqual(offer_problems(p), [])
        self.assertEqual(_gen_blocked(p), [])
        self.assertEqual(_qa_codes(p), set())
        self.assertTrue(_queue_offer_ok(p))

    def test_same_evidence_fails_in_normal_mode(self):  # 6.45 < 10 THB — ไม่ fallback เงียบ ๆ
        p = valid_product(mode="normal", price=129.0, rate=5.0)
        self.assertIn("COMMISSION_GATE_FAILED", {c for c, _ in offer_problems(p)})


class BlockedBeforeImagesTest(unittest.TestCase):
    def _assert_blocked(self, p, code):
        self.assertIn(code, {c for c, _ in offer_problems(p)})
        self.assertEqual(_gen_blocked(p), ["offer_unverified"])
        self.assertIn(code, _qa_codes(p))  # QA ใช้ตัวตรวจเดียวกัน
        self.assertFalse(_queue_offer_ok(p))

    def test_stale_offer(self):
        p = valid_product()
        p["offer_live_check"]["checked_at"] = yesterday_iso()
        self._assert_blocked(p, "OFFER_UNVERIFIED")

    def test_stale_commission(self):
        p = valid_product()
        p["social_commission_live_check"]["checked_at"] = yesterday_iso()
        self._assert_blocked(p, "COMMISSION_UNVERIFIED")

    def test_out_of_stock(self):
        p = valid_product()
        p["offer_live_check"]["in_stock"] = False
        self._assert_blocked(p, "OFFER_OUT_OF_STOCK")

    def test_price_out_of_policy_band(self):
        self._assert_blocked(valid_product(price=89.0, rate=9.0), "PRICE_GATE_FAILED")

    def test_commission_below_policy(self):
        self._assert_blocked(valid_product(price=129.0, rate=3.0), "COMMISSION_GATE_FAILED")

    def test_variant_mismatch_between_price_and_commission(self):
        p = valid_product()
        p["social_commission_live_check"]["variant"] = "สีขาว"
        self._assert_blocked(p, "VARIANT_MISMATCH")

    def test_item_mismatch(self):
        p = valid_product()
        p["offer_live_check"]["item_id"] = "999"
        self._assert_blocked(p, "OFFER_UNVERIFIED")

    def test_sub_id_not_verified_even_if_matched(self):
        p = valid_product()
        p["affiliate_link_destination_check"] = {"matched": True, "checked_at": p["offer_live_check"]["checked_at"]}
        self._assert_blocked(p, "LINK_UNVERIFIED")

    def test_sub_id_found_in_final_url_counts(self):
        p = valid_product()
        d = p["affiliate_link_destination_check"]
        d.pop("sub_id_match")
        d["final_url"] = "https://shopee.co.th/x?utm_content=" + p["sub_id"].strip("-")
        self.assertEqual(offer_problems(p), [])

    def test_missing_selection_mode_is_not_defaulted(self):
        p = valid_product()
        p.pop("selection_mode")
        self._assert_blocked(p, "SELECTION_MODE_MISSING")

    def test_product_json_missing_blocks_gen(self):
        self.assertEqual(_gen_blocked(None), ["product_json_unreadable"])

    def test_product_json_unreadable_blocks_gen(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "product.json").write_text("{not json", encoding="utf-8")
            out = gen_images.build_all_prompts({"products": [{"item_id": "1", "output_dir": d}]})
            self.assertEqual(out[0]["error"], "product_json_unreadable")


class RecordOfferCheckTest(unittest.TestCase):
    def test_record_requires_variant_and_consistent_mode(self):
        with tempfile.TemporaryDirectory() as d:
            pkg = Path(d)
            (pkg / "product.json").write_text(json.dumps({"item_id": "5", "selection_mode": "first_sale"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                prepare_assets.record_offer_check(pkg, mode="first_sale", variant=" ", variant_price=129,
                                                  in_stock=True, commission_rate=5)
            with self.assertRaises(ValueError):
                prepare_assets.record_offer_check(pkg, mode="normal", variant="a", variant_price=129,
                                                  in_stock=True, commission_rate=5)
            p = prepare_assets.record_offer_check(pkg, mode="first_sale", variant="a", variant_price=129,
                                                  in_stock=True, commission_rate=5)
            self.assertEqual(p["commission_estimate_at_offer_display_price_thb"], 6.45)


if __name__ == "__main__":
    unittest.main()
