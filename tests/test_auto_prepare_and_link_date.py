"""auto-prepare ห้าม mark_prepared เมื่อ BLOCKED + verify_link checked_at/cache ข้ามวัน (ใช้ mock/fixture ล้วน)"""
import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from zoneinfo import ZoneInfo

from scripts import auto_pick, offer_evidence, pipeline, verify_link
from scripts.verify_link import ErrorKind, LinkCheckResult, check_links_parallel

TZ = ZoneInfo("Asia/Bangkok")


class AutoPrepareTest(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.h = Path(self._t.name)
        self.sl = self.h / "shortlist-2099-01-01.json"
        self.sl.write_text(json.dumps({
            "primaries": [{"item_id": "1", "name": "a"}], "mode": "first_sale", "status": "pending",
            "veto_deadline": "2000-01-01T00:00:00+07:00"}), encoding="utf-8")

    def tearDown(self):
        self._t.cleanup()

    def _run(self, handoff: dict | None, exc: Exception | None = None):
        hp = self.h / "handoff-2099-01-01.json"
        if handoff is not None:
            hp.write_text(json.dumps(handoff), encoding="utf-8")
        with mock.patch.object(pipeline, "HANDOFF_DIR", self.h), \
                mock.patch.object(pipeline, "prepare", side_effect=exc, return_value=hp):
            rc = pipeline.run_auto_prepare(SimpleNamespace(dry_run=False))
        return rc, json.loads(self.sl.read_text(encoding="utf-8"))

    def test_blocked_not_marked_and_reason_kept(self):
        rc, d = self._run({"prepare_status": "blocked", "prepare_blocked_reason": "no verified candidates",
                           "products": [{"affiliate_link_destination_check": {"matched": False}}]})
        self.assertEqual(rc, 1)
        self.assertEqual(d["status"], "pending")  # ลองใหม่ได้
        self.assertFalse(d["last_prepare_attempt"]["ok"])
        self.assertEqual(d["last_prepare_attempt"]["reason"], "no verified candidates")
        self.assertEqual(d["prepare_attempts"], 1)

    def test_no_passing_link_not_marked_even_if_status_ok(self):
        rc, d = self._run({"prepare_status": "ok", "products": [{"affiliate_link_destination_check": {"matched": False}}]})
        self.assertEqual((rc, d["status"]), (1, "pending"))
        self.assertIn("no verified link", d["last_prepare_attempt"]["reason"])

    def test_prepare_exception_not_marked(self):
        rc, d = self._run(None, exc=ValueError("boom"))
        self.assertEqual((rc, d["status"]), (1, "pending"))
        self.assertIn("boom", d["last_prepare_attempt"]["reason"])

    def test_success_marked_prepared(self):
        rc, d = self._run({"prepare_status": "ok", "products": [{"affiliate_link_destination_check": {"matched": True}}]})
        self.assertEqual((rc, d["status"]), (0, "prepared"))
        self.assertTrue(d["last_prepare_attempt"]["ok"])

    def test_retry_after_blocked_then_success(self):
        self._run({"prepare_status": "blocked", "products": []})
        rc, d = self._run({"prepare_status": "ok", "products": [{"affiliate_link_destination_check": {"matched": True}}]})
        self.assertEqual((d["status"], d["prepare_attempts"]), ("prepared", 2))


class _Clock:
    def __init__(self, at: datetime):
        self.at = at

    def __call__(self):
        return self.at


class LinkCheckedAtTest(unittest.TestCase):
    LINK, IID = "https://s.shopee.co.th/w", "333"

    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.cache_path = Path(self._t.name) / "cache.json"
        self.clock = _Clock(datetime(2026, 12, 10, 21, 0, tzinfo=TZ))
        self._ps = [mock.patch.object(verify_link, "VERIFY_CACHE_PATH", self.cache_path),
                    mock.patch.object(verify_link, "_now", self.clock)]
        for p in self._ps:
            p.start()

    def tearDown(self):
        for p in self._ps:
            p.stop()
        self._t.cleanup()

    def _hop(self):
        return mock.patch("scripts.verify_link._next_hop", side_effect=["https://shopee.co.th/p-i.1.333", None])

    def test_checked_at_set_at_real_check_and_survives_reads(self):
        with self._hop():
            r = check_links_parallel([(self.LINK, self.IID)])[0]
        self.assertEqual(r.checked_at, "2026-12-10T21:00:00+07:00")
        self.clock.at = datetime(2026, 12, 10, 23, 30, tzinfo=TZ)  # วันเดียวกัน เวลาผ่านไป
        with mock.patch("scripts.verify_link._next_hop") as hop:
            r2 = check_links_parallel([(self.LINK, self.IID)])[0]
            hop.assert_not_called()  # cache วันเดียวกัน ไม่ยิงซ้ำ
        self.assertEqual(r2.checked_at, "2026-12-10T21:00:00+07:00")  # ไม่ใช่เวลาปัจจุบัน
        self.assertEqual(r2.to_dict()["checked_at"], "2026-12-10T21:00:00+07:00")
        self.assertEqual(json.loads(self.cache_path.read_text())[self.LINK]["checked_at"], "2026-12-10T21:00:00+07:00")

    def test_next_day_rechecks_before_pass(self):
        with self._hop():
            check_links_parallel([(self.LINK, self.IID)])
        self.clock.at = datetime(2026, 12, 11, 0, 5, tzinfo=TZ)  # ข้ามวัน Bangkok (อ่าน cache วันใหม่)
        with self._hop() as hop:
            r = check_links_parallel([(self.LINK, self.IID)])[0]
            self.assertTrue(hop.called)
        self.assertEqual(r.checked_at, "2026-12-11T00:05:00+07:00")

    def test_next_day_recheck_fail_stays_pending_not_old_pass(self):
        with self._hop():
            check_links_parallel([(self.LINK, self.IID)])
        self.clock.at = datetime(2026, 12, 11, 9, 0, tzinfo=TZ)
        with mock.patch("scripts.verify_link._next_hop", side_effect=TimeoutError("t")), \
                mock.patch("scripts.verify_link.time.sleep"):
            r = check_links_parallel([(self.LINK, self.IID)])[0]
        self.assertFalse(r.matched)
        self.assertEqual(r.error_kind, ErrorKind.TRANSIENT)
        # live QA ของ product ที่เก็บผลนี้ต้องไม่ผ่าน
        self.assertIsNotNone(offer_evidence.link_problem({"sub_id": "x", "affiliate_link_destination_check": r.to_dict()}))

    def test_cache_without_timestamp_is_rechecked(self):
        self.cache_path.write_text(json.dumps({self.LINK: {"matched": True, "expected_item_id": self.IID}}))
        with self._hop() as hop:
            check_links_parallel([(self.LINK, self.IID)])
            self.assertTrue(hop.called)

    def test_stale_check_fails_live_qa_link_problem(self):
        with self._hop():
            r = check_links_parallel([(self.LINK, self.IID)])[0]
        d = dict(r.to_dict(), sub_id_match=True)
        product = {"sub_id": "s", "affiliate_link_destination_check": d}
        with mock.patch.object(offer_evidence, "datetime") as dt:
            dt.now.return_value = datetime(2026, 12, 11, 9, 0, tzinfo=TZ)
            dt.fromisoformat = datetime.fromisoformat
            self.assertEqual(offer_evidence.link_problem(product), "destination check is not from today")
            dt.now.return_value = datetime(2026, 12, 10, 22, 0, tzinfo=TZ)
            self.assertIsNone(offer_evidence.link_problem(product))

    def test_package_reuse_same_day_only(self):
        pkg = Path(self._t.name) / "pkg"
        pkg.mkdir()
        prev = LinkCheckResult(self.LINK, self.IID, "u", True, self.IID, "", checked_at="2026-12-10T08:00:00+07:00").to_dict()
        (pkg / "product.json").write_text(json.dumps({"affiliate_link": self.LINK, "item_id": self.IID,
                                                      "affiliate_link_destination_check": prev}))
        with mock.patch("scripts.verify_link.check_links_parallel") as chk:
            r = verify_link.check_package_dir(pkg)
            chk.assert_not_called()
            self.assertEqual(r.checked_at, "2026-12-10T08:00:00+07:00")
            self.clock.at = datetime(2026, 12, 11, 8, 0, tzinfo=TZ)
            chk.return_value = [LinkCheckResult(self.LINK, self.IID, "", False, "", "x", checked_at="n")]
            verify_link.check_package_dir(pkg)
            chk.assert_called_once()

    def test_empty_link_has_no_checked_at(self):
        self.assertEqual(verify_link.check_link("", "1").checked_at, "")

    def test_destination_check_independent_from_offer_price_stock(self):
        """ลิงก์วันนี้ ≠ offer วันนี้: destination ผ่านแล้ว offer_problems ยังต้องฟ้อง OFFER_UNVERIFIED"""
        with self._hop():
            r = check_links_parallel([(self.LINK, self.IID)])[0]
        product = {"item_id": self.IID, "selection_mode": "first_sale", "affiliate_link_destination_check": r.to_dict()}
        today = self.clock.at.date()
        self.assertIn("OFFER_UNVERIFIED", [c for c, _ in offer_evidence.offer_problems(product, today)])
        # และกลับกัน offer สดไม่ทำให้ destination ผ่าน
        fresh = {"offer_live_check": {"verified": True, "checked_at": self.clock.at.isoformat()}}
        self.assertEqual(offer_evidence.link_problem(fresh), "no destination check")


if __name__ == "__main__":
    unittest.main()
