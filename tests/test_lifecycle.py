"""
Unit tests for scripts/lifecycle.py — mark-scheduled / mark-published / check-ready / import-reports
ใช้ temp dir ทั้งหมด ไม่แตะ output/ จริง
"""

import json
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import lifecycle

TZ = lifecycle.TZ


def _make_pkg(root: Path, name: str, item_id: str = "123", product_type: str = "storage_box", **post) -> Path:
    pkg = root / name
    pkg.mkdir(parents=True)
    (pkg / "product.json").write_text(
        json.dumps({"item_id": item_id, "product_type": product_type}), encoding="utf-8"
    )
    if post:
        (pkg / "post.json").write_text(json.dumps(post), encoding="utf-8")
    return pkg


class PackageSlotTests(unittest.TestCase):
    def test_slot_from_folder_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = _make_pkg(Path(tmp), "2026-12-10_2100-fan")
            self.assertEqual(lifecycle.package_slot(pkg), datetime(2026, 12, 10, 21, 0, tzinfo=TZ))

    def test_slot_fallback_post_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = _make_pkg(Path(tmp), "2026-12-10-fan", target_post_date="2026-12-10", target_post_slot="12:00")
            self.assertEqual(lifecycle.package_slot(pkg), datetime(2026, 12, 10, 12, 0, tzinfo=TZ))

    def test_slot_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = _make_pkg(Path(tmp), "fan-no-date")
            self.assertIsNone(lifecycle.package_slot(pkg))


class MarkPublishedTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.scheduled = root / "scheduled"
        self.published = root / "published"
        self.index = root / "published_index.json"
        self.index.write_text(json.dumps([{"item_id": "1", "folder": "old"}]), encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def _run(self, now, **kw):
        return lifecycle.mark_published(self.scheduled, self.published, self.index, now=now, **kw)

    def test_moves_past_slot_and_appends_index(self):
        _make_pkg(self.scheduled, "2026-12-10_1200-box", item_id="555", product_type="storage_box")
        res = self._run(datetime(2026, 12, 10, 12, 15, tzinfo=TZ))
        self.assertEqual(res.moved, ["2026-12-10_1200-box"])
        self.assertTrue((self.published / "2026-12-10_1200-box" / "product.json").exists())
        self.assertFalse((self.scheduled / "2026-12-10_1200-box").exists())
        idx = json.loads(self.index.read_text(encoding="utf-8"))
        self.assertEqual(len(idx), 2)
        self.assertEqual(idx[-1]["item_id"], "555")
        self.assertEqual(idx[-1]["posted_date"], "2026-12-10")
        self.assertEqual(idx[-1]["post_time"], "12:00")
        self.assertEqual(idx[-1]["folder"], "2026-12-10_1200-box")

    def test_keeps_future_and_within_grace(self):
        _make_pkg(self.scheduled, "2026-12-10_2100-fan")
        _make_pkg(self.scheduled, "2026-12-10_1200-box")
        res = self._run(datetime(2026, 12, 10, 12, 5, tzinfo=TZ))  # ยังไม่พ้น grace 10 นาที
        self.assertEqual(res.moved, [])
        self.assertEqual(sorted(res.pending), ["2026-12-10_1200-box", "2026-12-10_2100-fan"])

    def test_dry_run_changes_nothing(self):
        _make_pkg(self.scheduled, "2026-12-10_1200-box")
        before = self.index.read_text(encoding="utf-8")
        res = self._run(datetime(2026, 12, 11, tzinfo=TZ), dry_run=True)
        self.assertEqual(res.moved, ["2026-12-10_1200-box"])
        self.assertTrue((self.scheduled / "2026-12-10_1200-box").exists())
        self.assertEqual(self.index.read_text(encoding="utf-8"), before)

    def test_skip_when_already_in_published(self):
        _make_pkg(self.scheduled, "2026-12-10_1200-box")
        (self.published / "2026-12-10_1200-box").mkdir(parents=True)
        res = self._run(datetime(2026, 12, 11, tzinfo=TZ))
        self.assertEqual(res.skipped, {"2026-12-10_1200-box": "already_in_published"})
        self.assertTrue((self.scheduled / "2026-12-10_1200-box").exists())

    def test_skip_unknown_time_and_missing_item_id(self):
        _make_pkg(self.scheduled, "no-date-pkg")
        bad = self.scheduled / "2026-12-10_1200-empty"
        bad.mkdir(parents=True)
        res = self._run(datetime(2026, 12, 11, tzinfo=TZ))
        self.assertEqual(res.skipped["no-date-pkg"], "unknown_post_time")
        self.assertEqual(res.skipped["2026-12-10_1200-empty"], "missing_item_id")
        self.assertEqual(res.moved, [])

    def test_idempotent_second_run(self):
        _make_pkg(self.scheduled, "2026-12-10_1200-box")
        now = datetime(2026, 12, 11, tzinfo=TZ)
        self._run(now)
        res = self._run(now)
        self.assertEqual(res.moved, [])
        self.assertEqual(len(json.loads(self.index.read_text(encoding="utf-8"))), 2)

    def test_corrupt_index_stops_without_moving(self):
        _make_pkg(self.scheduled, "2026-12-10_1200-box")
        self.index.write_text("{not json", encoding="utf-8")
        with self.assertRaises(json.JSONDecodeError):
            self._run(datetime(2026, 12, 11, tzinfo=TZ))
        self.assertTrue((self.scheduled / "2026-12-10_1200-box").exists())


class MarkScheduledTests(unittest.TestCase):
    def test_moves_only_target_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ready, scheduled = root / "ready", root / "scheduled"
            _make_pkg(ready, "2026-12-12_1200-a")
            _make_pkg(ready, "2026-12-12_2100-b")
            _make_pkg(ready, "2026-12-13_1200-c")
            (ready / "pending-slot").mkdir()
            res = lifecycle.mark_scheduled("2026-12-12", ready, scheduled)
            self.assertEqual(res.moved, ["2026-12-12_1200-a", "2026-12-12_2100-b"])
            self.assertTrue((ready / "2026-12-13_1200-c").exists())
            self.assertTrue((ready / "pending-slot").exists())

    def test_invalid_date_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                lifecycle.mark_scheduled("12-12-2026", Path(tmp), Path(tmp) / "s")


class CheckReadyTests(unittest.TestCase):
    def test_old_scheduled_evening_counts_without_changing_its_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ready, scheduled = root / "ready", root / "scheduled"
            _make_pkg(scheduled, "2026-12-11_2100-old")
            rep = lifecycle.check_ready(ready, scheduled, ["19:30"], today=date(2026, 12, 10), days=1)
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["legacy_scheduled"]["2026-12-11"], ["2026-12-11_2100-old"])

    def test_reports_missing_slots(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ready, scheduled = root / "ready", root / "scheduled"
            _make_pkg(scheduled, "2026-12-11_1200-a")
            _make_pkg(ready, "2026-12-12_1200-b")
            _make_pkg(ready, "2026-12-12_2100-c")
            rep = lifecycle.check_ready(ready, scheduled, ["12:00", "21:00"], today=date(2026, 12, 10), days=2)
            self.assertFalse(rep["ok"])
            self.assertEqual(rep["missing"], ["2026-12-11 21:00"])

    def test_all_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ready = root / "ready"
            for n in ("2026-12-11_1200-a", "2026-12-11_2100-b"):
                _make_pkg(ready, n)
            rep = lifecycle.check_ready(ready, root / "none", ["12:00", "21:00"], today=date(2026, 12, 10), days=1)
            self.assertTrue(rep["ok"])


class ImportReportsTests(unittest.TestCase):
    def test_imports_only_new_or_changed_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reports, state = root / "reports", root / "state.json"
            reports.mkdir()
            (reports / "a.csv").write_text("x\n1\n", encoding="utf-8")
            calls: list[str] = []
            importer = lambda p: calls.append(Path(p).name)  # noqa: E731

            res = lifecycle.import_new_reports(reports, state, importer=importer)
            self.assertEqual(res.moved, ["a.csv"])
            res = lifecycle.import_new_reports(reports, state, importer=importer)
            self.assertEqual(res.moved, [])
            (reports / "a.csv").write_text("x\n1\n2\n", encoding="utf-8")
            res = lifecycle.import_new_reports(reports, state, importer=importer)
            self.assertEqual(res.moved, ["a.csv"])
            self.assertEqual(calls, ["a.csv", "a.csv"])

    def test_error_not_marked_imported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reports, state = root / "reports", root / "state.json"
            reports.mkdir()
            (reports / "bad.csv").write_text("x\n", encoding="utf-8")

            def boom(_):
                raise RuntimeError("parse fail")

            res = lifecycle.import_new_reports(reports, state, importer=boom)
            self.assertIn("bad.csv", res.skipped)
            self.assertFalse(state.exists())


class NotifyTests(unittest.TestCase):
    def test_passes_text_as_argv(self):
        from scripts import notify as nt
        with patch.object(nt, "send_ntfy", return_value=False), patch.object(nt.sys, "platform", "darwin"), \
                patch.object(nt.subprocess, "run") as run:
            lifecycle.notify('t"itle', 'msg" & do shell script "x')
            argv = run.call_args.args[0]
            self.assertEqual(argv[:2], ["osascript", "-e"])
            self.assertEqual(argv[3:], ['t"itle', 'msg" & do shell script "x'])
            self.assertNotIn("msg", argv[2])


if __name__ == "__main__":
    unittest.main()
