import tempfile
import unittest
from pathlib import Path

from scripts.analysis import hook_report


class HookReportTests(unittest.TestCase):
    def test_clicks_by_item_and_self_range(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "c.csv"
            f.write_text(
                "id,time,region,sub,ref\n"
                "a,2026-12-05 10:00:00,TH,STPPicks-Bin-12345678901-FB20261205---,Facebook\n"
                "b,2026-12-05 10:05:00,TH,STPPicks-12345678901FB20261205---,Others\n"
                "c,2026-12-06 09:00:00,TH,STPPicks-99999999999FB20261206---,Facebook\n",
                encoding="utf-8-sig")
            from datetime import datetime
            rng = [(datetime(2026, 12, 6, 8, 0), datetime(2026, 12, 6, 10, 0))]
            c = hook_report.load_clicks(str(f), rng)
            self.assertEqual(c["12345678901"], {"clicks": 2, "fb": 1})
            self.assertNotIn("99999999999", c)

    def test_summarize(self):
        packs = [{"item": "1", "type": "recurring"}, {"item": "2", "type": "recurring"}, {"item": "3", "type": "moment"}]
        agg = hook_report.summarize(packs, {"1": {"clicks": 4, "fb": 3}})
        self.assertEqual(agg["recurring"], {"posts": 2, "clicks": 4, "fb": 3, "zero": 1})
        self.assertEqual(agg["moment"]["zero"], 1)
