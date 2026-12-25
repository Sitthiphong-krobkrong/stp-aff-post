import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from scripts.browser_link import apply_links, build_body, build_snippet


class BrowserLinkTest(unittest.TestCase):
    def test_build_body_sets_sub_ids(self):
        body = build_body("123", "456", ("A", "B", "C", "D"))
        v = body["variables"]
        self.assertEqual(v["productOfferLinkParams"][0]["shopId"], 456)
        self.assertEqual(v["advancedLinkParams"]["subId1"], "A")
        self.assertEqual(v["advancedLinkParams"]["subId4"], "D")

    def test_snippet_has_items_and_no_secret(self):
        js = build_snippet([("23315758815", "930795898", "bathroom_deodorizer")], date(2026, 12, 14))
        self.assertIn("links-2026-12-14.json", js)
        self.assertIn("23315758815", js)
        self.assertNotIn("__ITEMS__", js)
        for bad in ("SPC_EC", "SPC_ST", "Cookie:"):
            self.assertNotIn(bad, js)
        line = next(l for l in js.splitlines() if "const items" in l)
        items = json.loads(line.split("=", 1)[1].strip().rstrip(";"))
        self.assertTrue(items[0]["sub_id"].endswith("FB20261214"))

    def test_apply_links(self):
        with tempfile.TemporaryDirectory() as d:
            pkg = Path(d) / "p"
            pkg.mkdir()
            (pkg / "product.json").write_text(json.dumps({"item_id": "1", "affiliate_link": "https://shopee.co.th/product/2/1"}))
            (pkg / "post.json").write_text(json.dumps({"affiliate_link": "x"}))
            links = Path(d) / "links.json"
            links.write_text(json.dumps({"1": {"link": "https://s.shopee.co.th/AbC", "sub_id": "S", "status": 200}}))
            ok = mock.Mock(matched=True)
            ok.to_dict.return_value = {"matched": True}
            self.assertEqual(apply_links(links, [pkg], verify=lambda pairs: [ok]), {"p": "ok"})
            self.assertEqual(json.loads((pkg / "product.json").read_text())["affiliate_link"], "https://s.shopee.co.th/AbC")
            bad = mock.Mock(matched=False)
            self.assertEqual(apply_links(links, [pkg], verify=lambda pairs: [bad]), {"p": "verify_failed"})
            # ไฟล์จาก offer_snippet (products + links) ใช้ได้เหมือนกัน
            scrape = Path(d) / "offer-scrape.json"
            scrape.write_text(json.dumps({"products": [], "links": {"1": {
                "link": "https://s.shopee.co.th/XyZ", "sub_id": "STPPicks-Box-11111111-FB20261217-B"}}}))
            with mock.patch("scripts.ab_variant.record_variant") as rec:
                self.assertEqual(apply_links(scrape, [pkg], verify=lambda pairs: [ok]), {"p": "ok"})
            rec.assert_called_once_with("1", "B")
            self.assertEqual(json.loads((pkg / "product.json").read_text())["ab_variant"], "B")


if __name__ == "__main__":
    unittest.main()
