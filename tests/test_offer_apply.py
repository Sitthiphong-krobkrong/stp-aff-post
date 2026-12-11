"""offer_apply + offer_snippet --packs: evidence อัตโนมัติเฉพาะกรณีไม่กำกวม"""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from scripts import offer_apply, offer_snippet


class OfferApplyTests(unittest.TestCase):
    def test_evidence_uses_lowest_stocked_model_when_api_sends_models(self):
        offer = {"found": True, "price_min": 150, "price_max": 170, "commission_rate": 12, "stock": 9,
                 "models": [{"name": "ตัววีเงิน 10 ตัว", "price": 150, "stock": 5},
                            {"name": "ตัววีดำ", "price": 140, "stock": 0},
                            {"name": "ตัววีขาว", "price": 170, "stock": 3}]}
        kw, why = offer_apply.evidence_for(offer)
        self.assertEqual((kw["variant"], kw["variant_price"]), ("ตัววีเงิน 10 ตัว", 150.0))
        self.assertEqual(why, "")

    def test_evidence_rules(self):
        ok, _ = offer_apply.evidence_for({"found": True, "price_min": 199, "price_max": 199, "commission_rate": 8, "stock": 5})
        self.assertEqual(ok["variant_price"], 199.0)
        for bad in (None, {"found": False}, {"found": True, "price_min": 100, "price_max": 200, "commission_rate": 8, "stock": 5},
                    {"found": True, "price_min": 199, "price_max": 199, "commission_rate": 8, "stock": None},
                    {"found": True, "price_min": 199, "price_max": 199, "commission_rate": 0, "stock": 3}):
            self.assertIsNone(offer_apply.evidence_for(bad)[0])

    def test_apply_records_evidence_and_manual_cmd(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            pk = root / "p1"; pk.mkdir()
            (pk / "product.json").write_text(json.dumps({"item_id": "1", "selection_mode": "first_sale"}))
            pk2 = root / "p2"; pk2.mkdir()
            (pk2 / "product.json").write_text(json.dumps({"item_id": "2", "selection_mode": "first_sale"}))
            f = root / "o.json"
            data = {"products": [], "links": {}, "offers": {
                "1": {"found": True, "price_min": 150, "price_max": 150, "commission_rate": 10, "stock": 9},
                "2": {"found": True, "price_min": 100, "price_max": 300, "commission_rate": 10, "stock": 9}}}
            f.write_text(json.dumps(data))
            res = offer_apply.apply(data, [pk, pk2], f)
        self.assertEqual(res["p1"]["evidence"], "ok")
        self.assertTrue(res["p2"]["evidence"].startswith("manual"))
        self.assertIn("offer-verify", res["p2"]["cmd"])

    def test_snippet_saved_to_file(self):
        with tempfile.TemporaryDirectory() as t:
            p = offer_snippet.save_snippet("x", out_dir=Path(t))
            self.assertTrue(p.exists())
            self.assertTrue(p.name.startswith("offer-"))


if __name__ == "__main__":
    unittest.main()
