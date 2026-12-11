"""Tests: order_attribution — map Conversion Report order -> post/variant ผ่าน Sub ID"""
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from scripts import order_attribution as oa
from scripts import weekly_report as wr

FIXTURE = Path(__file__).parent / "fixtures" / "conversion_report_sample.csv"


def _pack(root: Path, folder: str, item_id: str) -> None:
    d = root / "output" / "scheduled" / folder
    d.mkdir(parents=True)
    (d / "product.json").write_text(json.dumps({"item_id": item_id, "name": folder}), encoding="utf-8")


class AttributionTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _pack(self.root, "2026-12-12_1200-fan", "11111111111")
        _pack(self.root, "2026-12-12_2100-sharpener", "22222222222")
        (self.root / "data").mkdir()
        self.excl = {"order_ids": [{"order_id": "ORD-FRIEND", "note": "friend/ญาติ"}]}
        (self.root / "data" / "report_exclusions.json").write_text(json.dumps(self.excl), encoding="utf-8")
        self.store = self.root / "data" / "orders.json"

    def tearDown(self):
        self._tmp.cleanup()

    def _run(self) -> dict:
        r = oa.record_orders([FIXTURE], root=self.root, orders_path=self.store)
        self.orders = json.loads(self.store.read_text(encoding="utf-8"))["orders"]
        return r

    def test_parse_variant_and_post_item(self):
        recs = {r["order_id"]: r for r in oa.parse_conversion_csv(FIXTURE, {})}
        a = recs["ORD-ORGANIC-A"]
        self.assertEqual((a["post_item_id"], a["variant"]), ("11111111111", "A"))
        b = recs["ORD-CROSS-B"]  # ซื้อสินค้าอื่นในร้าน แต่ attribute ไปโพสต์ตาม Sub ID
        self.assertEqual((b["post_item_id"], b["purchased_item_id"], b["variant"]), ("22222222222", "99999999999", "B"))
        self.assertEqual(b["commission_thb"], 1015.5)
        self.assertEqual(a["order_time"], "2026-12-12T13:30:00+07:00")

    def test_classification_and_summary(self):
        self.assertEqual(self._run(), {"new": 6, "total": 6})
        o = self.orders
        self.assertTrue(o["ORD-ORGANIC-A:11111111111"]["organic"])
        self.assertEqual(o["ORD-ORGANIC-A:11111111111"]["pack"], "2026-12-12_1200-fan")
        self.assertTrue(o["ORD-CROSS-B:99999999999"]["organic"])
        self.assertIn("excluded", o["ORD-FRIEND:11111111111"]["reason"])
        self.assertIn("pre-post", o["ORD-PREPOST:22222222222"]["reason"])
        self.assertIn("unattributed", o["ORD-NOSUB:55555555555"]["reason"])
        s = oa.summarize(o)
        self.assertEqual((s["organic"], s["excluded"], s["cancelled"]), (2, 3, 1))
        self.assertEqual(s["by_variant"]["A"]["orders"], 1)
        self.assertEqual(s["by_variant"]["B"]["commission_thb"], 1015.5)
        self.assertIn("ORD-FRIEND", oa.render(o))

    def test_idempotent_and_reclassify_after_exclusion_change(self):
        self._run()
        r2 = self._run()
        self.assertEqual((r2["new"], r2["total"]), (0, 6))
        self.excl["order_ids"].append({"order_id": "ORD-ORGANIC-A", "note": "sister"})
        (self.root / "data" / "report_exclusions.json").write_text(json.dumps(self.excl), encoding="utf-8")
        self._run()
        self.assertFalse(self.orders["ORD-ORGANIC-A:11111111111"]["organic"])

    def test_item_level_exclusion(self):
        ex = {"items": [{"item_id": "11111111111", "note": "lamp"}]}
        rec = {"order_id": "X", "purchased_item_id": "11111111111", "post_item_id": "22222222222"}
        self.assertIn("lamp", oa.is_excluded("X", rec["purchased_item_id"], rec["post_item_id"], ex))

    def test_non_conversion_csv_returns_empty(self):
        f = self.root / "click.csv"
        f.write_text("รหัสคลิก,Sub_id\nc1,x\n", encoding="utf-8")
        self.assertEqual(oa.parse_conversion_csv(f, {}), [])

    def test_weekly_report_uses_orders(self):
        self._run()
        now = datetime(2026, 12, 13, 9, 0, tzinfo=wr.TZ)
        md = wr.build([], [], {}, {}, {}, 7, now, orders=self.orders)
        self.assertIn("organic จากโพสต์ในช่วงนี้: **2** order", md)
        self.assertIn("variant A: 1 order", md)
        self.assertIn("ไม่นับ ORD-FRIEND", md)


if __name__ == "__main__":
    unittest.main()
