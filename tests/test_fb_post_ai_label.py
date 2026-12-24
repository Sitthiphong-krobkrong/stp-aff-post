"""entry point (fb_post.main) ด้วย mock: ติดป้าย AI timeout แล้ว retry ต้องไม่สร้างโพสต์ซ้ำ"""
import contextlib
import io
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import requests

from scripts import fb_post


class _Resp:
    def __init__(self, body, code=200):
        self._b, self.status_code, self.content = body, code, b"1"

    def json(self):
        return self._b


class FakeSession:
    """นับ call ต่อ endpoint; ป้าย AI timeout ตามที่ตั้ง"""
    def __init__(self, label_fail=True):
        self.calls, self.label_fail = [], label_fail

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def post(self, url, data=None, files=None, timeout=0, **kw):
        self.calls.append(url)
        if url.endswith("/feed"):
            return _Resp({"id": "PAGE_POST_1"})
        if "is_ai_generated" in (data or {}):
            if self.label_fail:
                raise requests.Timeout("read timed out")
            return _Resp({"success": True})
        return _Resp({"id": "PHOTO"})


class AiLabelEntryPointTest(unittest.TestCase):
    def _run(self, argv, session):
        plan = {"uploads": [{"file": str(self.img), "url": "https://g/v1/P/photos", "data": {}}],
                "feed": {"url": "https://g/v1/P/feed", "data": {}}, "scheduled_publish_time": int(time.time()) + 3600}
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["fb_post.py", *argv]), \
                mock.patch.object(fb_post, "load_env", return_value={"FB_PAGE_ID": "P", "FB_PAGE_TOKEN": "T"}), \
                mock.patch.object(fb_post, "photo_plan", return_value=plan), \
                mock.patch.object(fb_post, "check_posting_rules", return_value=[]), \
                mock.patch.object(fb_post, "page_day_count", return_value=0), \
                mock.patch("scripts.release_gate.live_blockers", return_value=[]), \
                mock.patch.object(fb_post, "resolve_page_token", side_effect=lambda s, t, p, v: t), \
                mock.patch("requests.Session", return_value=session), \
                contextlib.redirect_stdout(out):
            code = fb_post.main()
        return code, out.getvalue()

    def test_timeout_keeps_id_and_retry_never_recreates_post(self):
        with tempfile.TemporaryDirectory() as d:
            pkg = Path(d)
            self.img = pkg / "a.jpg"
            self.img.write_bytes(b"x")
            (pkg / "post.json").write_text("{}", encoding="utf-8")
            s = FakeSession(label_fail=True)
            code, _ = self._run(["photos", "--package", str(pkg), "--live"], s)
            self.assertEqual(code, 2)  # โพสต์สร้างแล้ว ป้ายค้าง
            post = json.loads((pkg / "post.json").read_text())
            self.assertEqual(post["fb_scheduled"]["photos"], "PAGE_POST_1")
            self.assertTrue(post["fb_ai_label_pending"])
            self.assertIn("ai_label", post["fb_manual_pending"])
            # สร้างโพสต์ซ้ำต้องถูกปฏิเสธ ไม่เรียก /feed อีก
            code, out = self._run(["photos", "--package", str(pkg), "--live"], s)
            self.assertEqual(code, 1)
            self.assertIn("ห้ามโพสต์ซ้ำ", out)
            # retry เฉพาะป้ายด้วย id เดิม
            s2 = FakeSession(label_fail=False)
            code, _ = self._run(["ai-label", "--package", str(pkg), "--live"], s2)
            self.assertEqual(code, 0)
            self.assertEqual([u for u in s2.calls if u.endswith("/feed")], [])
            self.assertTrue(s2.calls[0].endswith("/PAGE_POST_1"))
            post = json.loads((pkg / "post.json").read_text())
            self.assertNotIn("fb_ai_label_pending", post)
            self.assertNotIn("ai_label", post.get("fb_manual_pending", []))
            self.assertEqual(len([u for u in s.calls if u.endswith("/feed")]), 1)  # /feed รวมครั้งเดียว


if __name__ == "__main__":
    unittest.main()
