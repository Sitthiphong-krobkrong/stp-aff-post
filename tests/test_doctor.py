"""Unit tests for scripts/doctor.py — validate_queue + doctor checks (temp dir ทั้งหมด)"""

import json
import os
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import doctor
from scripts.doctor import FAIL, OK, WARN

TODAY = date(2026, 12, 11)


def _pack(root: Path, stage: str, name: str, item_id: str, ptype: str, variant: str = "A",
          caption: str | None = None, sub_id: str | None = None, fb: str = "") -> Path:
    pkg = root / "output" / stage / name
    pkg.mkdir(parents=True)
    link = f"https://s.shopee.co.th/{item_id}"
    sub = sub_id if sub_id is not None else f"STPPicks-{ptype.title()}-{item_id}-FB20261212-{variant}"
    (pkg / "product.json").write_text(json.dumps({"item_id": item_id, "product_type": ptype, "sub_id": sub}), encoding="utf-8")
    cap = caption or f"hook {item_id}\nพิกัด : {link}"
    post = {"item_id": item_id, "affiliate_link": link, "caption": cap}
    if fb:
        post["fb_scheduled"] = {"photos": fb}
    (pkg / "post.json").write_text(json.dumps(post), encoding="utf-8")
    return pkg


def _levels(findings, area=None):
    return [(f.level, f.area) for f in findings if area is None or f.area == area]


class ValidateQueueTests(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.root = Path(self._t.name)

    def tearDown(self):
        self._t.cleanup()

    def _val(self):
        return doctor.validate_queue(self.root, TODAY)

    def test_clean_queue_passes(self):
        _pack(self.root, "ready-to-post", "2026-12-12_1200-fan", "11111111", "fan", "A")
        _pack(self.root, "scheduled", "2026-12-12_2100-mop", "22222222", "mop", "B", fb="1_2")
        self.assertEqual(self._val(), [])

    def test_2100_not_on_fb_fails(self):
        _pack(self.root, "ready-to-post", "2026-12-12_2100-fan", "11111111", "fan")
        self.assertTrue(any("เวลา 21:00" in f.msg for f in self._val()))

    def test_more_than_two_per_day(self):
        for i, t in enumerate(("1200", "2100", "1200")):
            _pack(self.root, "scheduled", f"2026-12-12_{t}-p{i}", f"3333333{i}", f"type{i}")
        msgs = [f.msg for f in self._val()]
        self.assertTrue(any("สูงสุด 2" in m for m in msgs))

    def test_bad_slot_time(self):
        _pack(self.root, "ready-to-post", "2026-12-12_1500-fan", "11111111", "fan")
        self.assertTrue(any("เวลา 15:00" in f.msg for f in self._val()))

    def test_sub_id_without_item_id(self):
        _pack(self.root, "ready-to-post", "2026-12-12_1200-fan", "11111111", "fan", sub_id="STPPicks-Fan-99999999-FB20261212-A")
        self.assertTrue(any(f.level == FAIL and "Sub ID" in f.msg for f in self._val()))

    def test_caption_missing_link(self):
        _pack(self.root, "ready-to-post", "2026-12-12_1200-fan", "11111111", "fan", caption="no link here")
        self.assertTrue(any("ไม่มี affiliate link" in f.msg for f in self._val()))

    def test_repost_same_item_within_14_days(self):
        _pack(self.root, "scheduled", "2026-12-12_1200-fan", "11111111", "fan", "A")
        _pack(self.root, "published", "2026-12-05_1200-fan", "11111111", "other", "A")
        self.assertTrue(any(f.area == "repost" and "item เดียวกับ" in f.msg for f in self._val()))

    def test_same_item_after_14_days_ok(self):
        _pack(self.root, "scheduled", "2026-12-25_1200-fan", "11111111", "fan", "A")
        _pack(self.root, "published", "2026-12-05_1200-fan", "11111111", "other", "A")
        self.assertEqual([f for f in self._val() if f.area == "repost"], [])

    def test_repost_via_published_index(self):
        _pack(self.root, "scheduled", "2026-12-12_1200-fan", "11111111", "fan", "A")
        (self.root / "output" / "published_index.json").write_text(
            json.dumps([{"item_id": "11111111", "product_type": "x", "posted_date": "2026-12-01"}]), encoding="utf-8")
        self.assertTrue(any("published_index" in f.msg for f in self._val()))

    def test_duplicate_caption(self):
        _pack(self.root, "scheduled", "2026-12-12_1200-a", "11111111", "fan", "A", caption="same hook\nพิกัด : x")
        _pack(self.root, "scheduled", "2026-12-13_1200-b", "22222222", "mop", "A", caption="same hook\nพิกัด : y")
        self.assertTrue(any("caption ซ้ำ" in f.msg for f in self._val()))

    def test_duplicate_product_type_in_queue(self):
        _pack(self.root, "scheduled", "2026-12-12_1200-a", "11111111", "fan", "A")
        _pack(self.root, "scheduled", "2026-12-13_1200-b", "22222222", "fan", "B")
        self.assertTrue(any(f.level == FAIL and f.area == "type" for f in self._val()))

    def test_type_seen_in_published_is_warn_only(self):
        _pack(self.root, "scheduled", "2026-12-12_1200-a", "11111111", "fan", "A")
        (self.root / "output" / "published_index.json").write_text(
            json.dumps([{"item_id": "9", "product_type": "fan", "posted_date": "2026-11-01"}]), encoding="utf-8")
        got = [f for f in self._val() if f.area == "type"]
        self.assertEqual([f.level for f in got], [WARN])

    def test_ab_pair_not_enforced_and_old_2100_pack_allowed(self):
        _pack(self.root, "scheduled", "2026-12-12_1200-a", "11111111", "fan", "A")
        _pack(self.root, "scheduled", "2026-12-12_2100-b", "22222222", "mop", "A", fb="1_2")   # pack เก่า _2100 ที่อยู่บน FB แล้วยังใช้ได้
        self.assertFalse([f for f in self._val() if f.level == FAIL])

    def test_horizon_accepts_old_2100_as_evening(self):
        _pack(self.root, "scheduled", "2026-12-12_1200-a", "11111111", "fan")
        _pack(self.root, "scheduled", "2026-12-12_2100-b", "22222222", "mop")
        self.assertNotIn("ไม่มี pack 2026-12-12 19:30", {f.msg for f in doctor.check_horizon(self.root, 1, TODAY)})

    def test_past_pack_in_queue_warns_not_fails(self):
        _pack(self.root, "scheduled", "2026-12-10_1200-a", "11111111", "fan")
        got = self._val()
        self.assertEqual(_levels(got), [(WARN, "queue")])


class DoctorChecksTests(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.root = Path(self._t.name)

    def tearDown(self):
        self._t.cleanup()

    def test_env_never_prints_token(self):
        (self.root / ".env").write_text("FB_PAGE_ID=123\nFB_PAGE_TOKEN=SECRET_TOKEN_VALUE\n", encoding="utf-8")
        os.chmod(self.root / ".env", 0o600)
        old = {k: os.environ.pop(k, None) for k in ("FB_PAGE_ID", "FB_PAGE_TOKEN")}
        try:
            got = doctor.check_env(self.root)
        finally:
            for k, v in old.items():
                if v is not None:
                    os.environ[k] = v
        self.assertEqual([f.level for f in got], [OK])
        self.assertNotIn("SECRET_TOKEN_VALUE", doctor.render(got))

    def test_env_loose_permission_warns(self):
        (self.root / ".env").write_text("FB_PAGE_ID=1\nFB_PAGE_TOKEN=t\n", encoding="utf-8")
        os.chmod(self.root / ".env", 0o644)
        self.assertIn(WARN, [f.level for f in doctor.check_env(self.root)])

    def test_cookie_missing_and_age(self):
        self.assertEqual(doctor.check_cookie_age(self.root)[0].level, FAIL)
        c = self.root / ".shopee_session.json"
        c.write_text("{}", encoding="utf-8")
        self.assertEqual(doctor.check_cookie_age(self.root)[0].level, OK)
        old = datetime.now(doctor.TZ).timestamp() - 10 * 86400
        os.utime(c, (old, old))
        self.assertEqual(doctor.check_cookie_age(self.root)[0].level, WARN)

    def test_launchd_missing_job_fails_on_mac(self):
        d = self.root / "ops" / "launchd"
        d.mkdir(parents=True)
        (d / "com.x.a.plist").write_text("", encoding="utf-8")
        (d / "com.x.b.plist").write_text("", encoding="utf-8")
        agents = self.root / "agents"
        agents.mkdir()
        (agents / "com.x.a.plist").write_text("", encoding="utf-8")
        got = doctor.check_launchd(self.root, "darwin", lambda: {"com.x.a"}, agents_dir=agents)
        self.assertTrue(any(f.level == FAIL and "com.x.b" in f.msg for f in got))
        (agents / "com.x.b.plist").write_text("", encoding="utf-8")
        got = doctor.check_launchd(self.root, "darwin", lambda: {"com.x.a", "com.x.b"}, agents_dir=agents)
        self.assertFalse(any(f.level == FAIL and f.area == "launchd" and "job ไม่ได้ load" in f.msg for f in got))

    def test_launchd_non_mac_is_warn_and_stale_heartbeat_fails(self):
        logs = self.root / "output" / "logs"
        logs.mkdir(parents=True)
        (logs / "last_run.json").write_text(json.dumps({"check-ready": "2026-12-01T08:00:00+07:00",
                                                        "mark-published": "2026-12-11T08:00:00+07:00"}), encoding="utf-8")
        now = datetime(2026, 12, 11, 9, 0, tzinfo=doctor.TZ)
        got = doctor.check_launchd(self.root, "linux", now=now)
        self.assertEqual(got[0].level, WARN)
        self.assertTrue(any(f.level == FAIL and f.msg.startswith("check-ready") for f in got))
        self.assertTrue(any(f.level == OK and f.msg.startswith("mark-published") for f in got))

    def test_horizon_levels(self):
        _pack(self.root, "scheduled", "2026-12-12_1200-a", "11111111", "fan")
        got = doctor.check_horizon(self.root, 3, TODAY)
        by = {f.msg: f.level for f in got}
        self.assertNotIn("ไม่มี pack 2026-12-12 12:00", by)
        self.assertEqual(by["ไม่มี pack 2026-12-12 19:30"], FAIL)
        self.assertEqual(by["ไม่มี pack 2026-12-14 12:00"], WARN)

    def test_stuck_pack_near_date_fails(self):
        pkg = _pack(self.root, "ready-to-post", "2026-12-12_1200-a", "11111111", "fan")
        got = doctor.check_stuck(self.root, TODAY)
        self.assertEqual(got[0].level, FAIL)
        self.assertIn(pkg.name, got[0].msg)

    def test_exit_code(self):
        self.assertEqual(doctor.exit_code([doctor.Finding(WARN, "a", "b")]), 0)
        self.assertEqual(doctor.exit_code([doctor.Finding(FAIL, "a", "b")]), 1)


if __name__ == "__main__":
    unittest.main()
