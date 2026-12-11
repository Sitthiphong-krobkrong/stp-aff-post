import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest import mock

from scripts import pipeline

POOL = [
    {"item_id": "1", "name": "ไฟฉาย A", "product_type": "flashlight"},
    {"item_id": "2", "name": "ไฟฉาย B", "product_type": "flashlight"},
    {"item_id": "3", "name": "แก้ว", "product_type": "insulated_mug"},
    {"item_id": "4", "name": "กล่อง", "product_type": "storage_box"},
    {"item_id": "5", "name": "เมาส์", "product_type": "wireless_mouse"},
    {"item_id": "6", "name": "พัดลม", "product_type": "standing_fan"},
    {"item_id": "7", "name": "หมอน", "product_type": "bed_pillow"},
    {"item_id": "8", "name": "ไขควง", "product_type": "screwdriver_set"},
]


def fake_shortlist(count, spares, mode, target_date, exclude_ids, exclude_types):
    rows = [dict(r) for r in POOL if r["item_id"] not in exclude_ids
            and pipeline.type_key(r["product_type"], r["name"]) not in exclude_types][:count + spares]
    res = mock.Mock(insufficient=len(rows) < count)
    res.to_dict.return_value = {"primaries": rows[:count], "spares": rows[count:]}
    return res


class DailyShortlistTest(unittest.TestCase):
    def test_multi_day_no_duplicates(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with mock.patch.object(pipeline, "HANDOFF_DIR", root / "h"), \
                    mock.patch.object(pipeline, "READY_DIR", root / "r"), \
                    mock.patch.object(pipeline, "SCHEDULED_DIR", root / "s"), \
                    mock.patch.object(pipeline, "shortlist", side_effect=fake_shortlist):
                args = Namespace(days_ahead=3, count=2, spares=2, mode="normal", notify=False, force=False)
                self.assertEqual(pipeline.run_daily_shortlist(args), 0)
                files = sorted((root / "h").glob("shortlist-*.json"))
                self.assertEqual(len(files), 3)
                ids, types = [], []
                for f in files:
                    for e in json.loads(f.read_text())["primaries"]:
                        ids.append(e["item_id"])
                        types.append(pipeline._entry_type(e))
                self.assertEqual(len(ids), 6)
                self.assertEqual(len(set(ids)), 6)
                self.assertEqual(len(set(types)), 6)
                # รันซ้ำ: ไม่ทับ shortlist เดิม
                pipeline.run_daily_shortlist(args)
                self.assertEqual(sorted((root / "h").glob("shortlist-*.json")), files)


class GateTest(unittest.TestCase):
    def _p(self, price, sales):
        from scripts.scrape import Product
        p = mock.Mock(spec=Product)
        p.price_range, p.sales_count = price, sales
        return p

    def test_normal_gate(self):
        from scripts.product_select import normal_gate_pass
        self.assertTrue(normal_gate_pass(self._p("฿126-129", 5000))[0])
        self.assertFalse(normal_gate_pass(self._p("฿665-1235", 7000))[0])
        self.assertFalse(normal_gate_pass(self._p("฿79", 5000))[0])
        self.assertFalse(normal_gate_pass(self._p("฿390", 15))[0])

    def test_veto_loaded(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "veto.json"
            f.write_text(json.dumps({"item_ids": {"9": "x"}, "keywords": ["น้ำพริก"]}), encoding="utf-8")
            idx = Path(d) / "index.json"
            idx.write_text(json.dumps([{"item_id": "7", "reason": "dropped"}, {"item_id": "8", "reason": "duplicate"}]), encoding="utf-8")
            with mock.patch.object(pipeline, "VETO_PATH", f), mock.patch.object(pipeline, "ARCHIVE_INDEX_PATH", idx):
                self.assertEqual(pipeline._load_veto(), ({"9", "7"}, ["น้ำพริก"]))

    def test_real_veto_blocks_shoe_display_products(self):
        ids, kws = pipeline._load_veto()
        self.assertIn("18910836572", ids)
        for name in ("ที่ตั้งโชว์สินค้า โชว์รองเท้าตัววี ตั้งได้", "ชั้นวางรองเท้า 3 ชั้น", "Sneaker Display Stand", "shoe rack"):
            self.assertTrue(any(k in name.lower() for k in kws), name)


if __name__ == "__main__":
    unittest.main()
