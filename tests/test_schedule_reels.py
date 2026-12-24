"""schedule_reels: ตรวจ folder แบบ offline + ยิงผ่าน session ปลอม (ไม่มี network)"""
import contextlib
import io
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from scripts import fb_post, schedule_reels

NOW = datetime(2026, 12, 24, 20, 0, tzinfo=fb_post.TZ)
GOOD = {"w": 1080, "h": 1920, "codec": "h264", "duration": 14.0, "size": 1000}


def make_folder(root: Path, name: str, link: str = "https://s.shopee.co.th/aaa") -> Path:
    folder = root / name
    folder.mkdir()
    (folder / "final.mp4").write_bytes(b"0" * 10)
    (folder / "caption-reel.txt").write_text(f"บรรทัดแรก\nบรรทัดสอง\n\n{link}\n", encoding="utf-8")
    return folder


class Response:
    def __init__(self, body, status=200):
        self.status_code, self._body, self.content = status, body, b"x"

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, fail_finish=False):
        self.fail_finish = fail_finish
        self.finishes = []

    def get(self, url, **kw):
        if "access_token" in (kw.get("params") or {}).get("fields", ""):
            return Response({"access_token": "PAGE"})
        return Response({"status": {"publishing_phase": {"publish_status": "scheduled"}}})

    def post(self, url, **kw):
        data = kw.get("data")
        if "rupload" in url:
            return Response({"success": True})
        if data["upload_phase"] == "start":
            return Response({"video_id": "V1"})
        if self.fail_finish:
            raise OSError("timeout token=SECRET")
        self.finishes.append(data)
        return Response({"success": True})


class ScheduleReelsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.env = {"FB_PAGE_ID": "1", "FB_PAGE_TOKEN": "SECRET"}

    def plans(self, *folders, **kw):
        kw.setdefault("prober", lambda _: GOOD)
        return schedule_reels.build_plans(list(folders), "1", "v27.0", now=NOW, **kw)

    def test_plan_sets_date_time_and_ai_label(self):
        _, plan, why = self.plans(make_folder(self.root, "2026-12-28-neck-pillow"))[0]
        self.assertEqual(why, "")
        self.assertEqual(plan["scheduled_local"], "2026-12-28T12:00:00+07:00")
        self.assertEqual(plan["finish"]["data"]["is_ai_generated"], "true")
        self.assertEqual(plan["finish"]["data"]["video_state"], "SCHEDULED")

    def test_rejects_bad_caption_video_and_window(self):
        no_link = make_folder(self.root, "2026-12-28-a", link="")
        short = make_folder(self.root, "2026-12-29-b", link="https://s.shopee.co.th/bbb")
        past = make_folder(self.root, "2026-12-01-c", link="https://s.shopee.co.th/ccc")
        self.assertIsNone(self.plans(no_link)[0][1])
        self.assertIn("duration", self.plans(short, prober=lambda _: {**GOOD, "duration": 5.0})[0][2])
        self.assertIsNone(self.plans(past)[0][1])

    def test_rejects_duplicate_link_and_day(self):
        a = make_folder(self.root, "2026-12-28-a")
        b = make_folder(self.root, "2026-12-29-b")
        c = make_folder(self.root, "2026-12-28-c", link="https://s.shopee.co.th/ccc")
        rows = self.plans(a, b, c)
        self.assertIn("ลิงก์ซ้ำ", rows[1][2])
        self.assertIn("วันซ้ำ", rows[2][2])

    def test_live_records_state_and_never_creates_twice(self):
        folder = make_folder(self.root, "2026-12-28-a")
        session = FakeSession()
        done = schedule_reels.run_live(self.plans(folder), self.env, session)
        self.assertTrue(done[0][1], done[0][2])
        self.assertIn("V1", done[0][2])
        state = json.loads((folder / "fb-reel.json").read_text(encoding="utf-8"))
        self.assertEqual((state["video_id"], state["scheduled"]), ("V1", True))
        self.assertIn("ไม่สร้างซ้ำ", self.plans(folder)[0][2])
        self.assertEqual(len(session.finishes), 1)

    def test_interrupted_run_blocks_retry_and_masks_token(self):
        folder = make_folder(self.root, "2026-12-28-a")
        done = schedule_reels.run_live(self.plans(folder), self.env, FakeSession(fail_finish=True))
        self.assertFalse(done[0][1])
        self.assertNotIn("SECRET", done[0][2])
        self.assertIn("ค้างจากรอบก่อน", self.plans(folder)[0][2])

    def test_live_requires_explicit_folders(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(schedule_reels.main(["--live"]), 1)
        self.assertIn("ต้องระบุ folder", out.getvalue())

    def test_dry_run_writes_nothing_and_uses_no_network(self):
        folder = make_folder(self.root, "2099-01-01-a")
        out = io.StringIO()
        with patch.object(fb_post, "run_reel", side_effect=AssertionError("network")), \
                patch.object(fb_post, "check_window"), \
                patch.object(schedule_reels, "check", return_value=[]), \
                patch("subprocess.run") as run, contextlib.redirect_stdout(out):
            run.return_value.stdout = '{"streams":[{"width":1080,"height":1920}],"format":{"duration":"14"}}'
            self.assertEqual(schedule_reels.main([str(folder)]), 0)
        self.assertFalse((folder / "fb-reel.json").exists())


if __name__ == "__main__":
    unittest.main()
