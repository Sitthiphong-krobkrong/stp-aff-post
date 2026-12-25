import json
import tempfile
import unittest
from pathlib import Path

from scripts.vss import (
    categorize,
    pick_daily,
    score_product,
    tier_of,
    video_candidate_for,
)


class VssTest(unittest.TestCase):
    def test_tiers(self):
        self.assertEqual([tier_of(s) for s in (95, 85, 60, 59)], ["S", "A", "B", "C"])

    def test_categorize(self):
        self.assertEqual(categorize("flashlight")[1], 98)
        self.assertEqual(categorize("drain_unclogger")[1], 45)
        self.assertEqual(categorize("insulated_coffee_mug")[0], "Everyday Essentials")
        self.assertEqual(categorize("zzz")[1], 70)

    def test_criteria_formula(self):
        r = score_product({"vss": {"visual": 100, "reference": 100, "consistency": 50,
                                   "lifestyle": 100, "independence": 100}})
        self.assertEqual((r.score, r.tier, r.method), (90, "S", "criteria"))

    def _pkg(self, root, name, ptype):
        p = root / name
        p.mkdir()
        (p / "product.json").write_text(json.dumps({"product_type": ptype}), encoding="utf-8")
        return p

    def test_pick_daily_writes_candidate(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self._pkg(root, "2026-12-14_1200-a", "drain_unclogger")
            best = self._pkg(root, "2026-12-14_2100-b", "flashlight")
            rep = pick_daily("2026-12-14", [root])
            self.assertEqual(rep["picked"], best.name)
            self.assertTrue((best / "video-candidate.md").exists())
            self.assertTrue(json.loads((best / "product.json").read_text())["video_recommended"])
            self.assertEqual(video_candidate_for("2026-12-14", [root]), best.name)

    def test_all_below_b(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = self._pkg(root, "2026-12-14_1200-a", "vacuum")
            rep = pick_daily("2026-12-14", [root])
            self.assertTrue(rep["all_below_b"])
            self.assertIsNone(rep["picked"])
            self.assertFalse((p / "video-candidate.md").exists())


if __name__ == "__main__":
    unittest.main()
