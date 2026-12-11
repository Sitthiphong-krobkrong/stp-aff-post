"""candidate_grid: วาดได้แม้ไม่มีรูป และเลขเรียง primaries ก่อน spares"""
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from scripts import candidate_grid

E = {"name": "ทดสอบ", "price_range": "฿199", "sales_count": 6000, "rating": 4.9, "commission_rate": 10.0,
     "product_type": "x", "image_url": "https://example.com/a.jpg"}


class GridTests(unittest.TestCase):
    def test_build_with_and_without_image(self):
        with tempfile.TemporaryDirectory() as t:
            data = {"primaries": [E, E], "spares": [E, E, E]}
            out = candidate_grid.build_grid(data, Path(t) / "g.png", fetch=lambda u: Image.new("RGB", (50, 80), "red"))
            self.assertTrue(out.exists())
            out2 = candidate_grid.build_grid(data, Path(t) / "g2.png", fetch=lambda u: None)
            self.assertGreater(Image.open(out2).height, 400)

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            candidate_grid.build_grid({"primaries": [], "spares": []}, Path("/tmp/x.png"))

    def test_card_lines_commission(self):
        self.assertIn("~฿20", candidate_grid.card_lines(E)[2])

    def test_non_https_not_fetched(self):
        self.assertIsNone(candidate_grid.fetch_image("http://x/a.jpg"))


if __name__ == "__main__":
    unittest.main()


class BatchTests(unittest.TestCase):
    def test_merge_batch_slots_and_order(self):
        m = candidate_grid.merge_batch([("2026-12-14", {"primaries": [E, E], "spares": [E]}),
                                        ("2026-12-15", {"primaries": [E, E], "spares": []})])
        self.assertEqual([e["_slot"] for e in m["primaries"]],
                         ["12-14 12:00", "12-14 21:00", "12-15 12:00", "12-15 21:00"])
        self.assertEqual(len(m["spares"]), 1)

    def test_review_sheet(self):
        from scripts import review_sheet
        from scripts.prepare_assets import IMAGE_NAMES
        with tempfile.TemporaryDirectory() as t:
            pk = Path(t) / "p"; (pk / "generated").mkdir(parents=True)
            for n in IMAGE_NAMES:
                Image.new("RGB", (400, 400), "blue").save(pk / "generated" / n)
            self.assertTrue(review_sheet.build_sheet([pk], Path(t) / "r.png").exists())
            with self.assertRaises(ValueError):
                review_sheet.build_sheet([Path(t) / "none"], Path(t) / "r2.png")
