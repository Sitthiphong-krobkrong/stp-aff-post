import json
import unittest
from datetime import date

from scripts.browser_link import build_body, build_snippet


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
        line = [l for l in js.splitlines() if "const items" in l][0]
        items = json.loads(line.split("=", 1)[1].strip().rstrip(";"))
        self.assertTrue(items[0]["sub_id"].endswith("FB20261214"))


if __name__ == "__main__":
    unittest.main()
