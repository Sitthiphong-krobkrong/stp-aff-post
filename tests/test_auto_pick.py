import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from scripts import auto_pick, offer_snippet

TZ = ZoneInfo("Asia/Bangkok")


def _entry(i, t):
    return {"item_id": str(i), "name": f"item{i}", "product_type": t}


def _write(h: Path, d: str, **kw):
    data = {"primaries": [_entry(1, "a"), _entry(2, "b")], "spares": [_entry(3, "c"), _entry(4, "d")],
            "count_requested": 2, "mode": "first_sale", **kw}
    (h / f"shortlist-{d}.json").write_text(json.dumps(data), encoding="utf-8")


class VetoTest(unittest.TestCase):
    def test_veto_swaps_first_spare_and_records(self):
        with tempfile.TemporaryDirectory() as t:
            h, vp = Path(t), Path(t) / "veto.json"
            _write(h, "2026-12-14")
            res = auto_pick.veto(h, "2026-12-14", "2", veto_path=vp)
            d = json.loads((h / "shortlist-2026-12-14.json").read_text())
            self.assertEqual([e["item_id"] for e in d["primaries"]], ["1", "3"])
            self.assertEqual([e["item_id"] for e in d["spares"]], ["4"])
            self.assertEqual(res["replacement"], "item3")
            self.assertIn("2", json.loads(vp.read_text())["item_ids"])
            self.assertFalse(d["insufficient"])

    def test_veto_by_product_type_and_no_spare(self):
        with tempfile.TemporaryDirectory() as t:
            h, vp = Path(t), Path(t) / "veto.json"
            _write(h, "2026-12-14", spares=[])
            auto_pick.veto(h, "2026-12-14", "a", veto_path=vp)
            d = json.loads((h / "shortlist-2026-12-14.json").read_text())
            self.assertEqual(len(d["primaries"]), 1)
            self.assertTrue(d["insufficient"])

    def test_veto_unknown_or_prepared_refused(self):
        with tempfile.TemporaryDirectory() as t:
            h, vp = Path(t), Path(t) / "veto.json"
            _write(h, "2026-12-14")
            with self.assertRaises(SystemExit):
                auto_pick.veto(h, "2026-12-14", "9", veto_path=vp)
            _write(h, "2026-12-15", status="prepared")
            with self.assertRaises(SystemExit):
                auto_pick.veto(h, "2026-12-15", "1", veto_path=vp)


class DueTest(unittest.TestCase):
    def test_due_only_after_deadline_and_pending(self):
        with tempfile.TemporaryDirectory() as t:
            h = Path(t)
            now = datetime(2026, 12, 11, 20, 0, tzinfo=TZ)
            _write(h, "2026-12-13", veto_deadline="2026-12-11T19:30+07:00", status="pending")
            _write(h, "2026-12-14", veto_deadline="2026-12-11T23:00+07:00", status="pending")
            _write(h, "2026-12-15", veto_deadline="2026-12-11T19:30+07:00", status="prepared")
            _write(h, "2026-12-10", veto_deadline="2026-12-09T19:30+07:00", status="pending")  # วันผ่านแล้ว
            _write(h, "2026-12-16")  # ไม่มี deadline = ไม่ใช่ auto-pick
            names = [f.stem for f in auto_pick.due_files(h, now=now)]
            self.assertEqual(names, ["shortlist-2026-12-13"])

    def test_stamp_deadline_idempotent(self):
        now = datetime(2026, 12, 11, 7, 30, tzinfo=TZ)
        d = auto_pick.stamp_deadline({}, 12, now)
        self.assertEqual(d["veto_deadline"], "2026-12-11T19:30+07:00")
        d2 = auto_pick.stamp_deadline(d, 99, now)
        self.assertEqual(d2["veto_deadline"], "2026-12-11T19:30+07:00")


class WeekSnippetTest(unittest.TestCase):
    def test_within_days_filters_packs(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            for i, d in enumerate(["2026-12-12", "2026-12-17", "2026-12-25"]):
                p = root / "ready-to-post" / f"{d}_1200-x{i}"
                p.mkdir(parents=True)
                (p / "product.json").write_text(json.dumps(
                    {"item_id": str(100 + i), "target_post_date": d, "shop_id": "9", "product_type": f"type_{i}", "name": "n"}))
            with mock.patch("scripts.offer_evidence.offer_problems", return_value=["stale"]):
                force, _ = offer_snippet.packs_needing_refresh(root, within_days=7, today=date(2026, 12, 11))
                self.assertEqual(sorted(f[0] for f in force), ["100", "101"])
                allf, _ = offer_snippet.packs_needing_refresh(root)
                self.assertEqual(len(allf), 3)


if __name__ == "__main__":
    unittest.main()
