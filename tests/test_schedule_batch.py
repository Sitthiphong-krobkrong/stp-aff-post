"""schedule-batch ผ่าน fb_post.main จริง + Page ปลอม (ไม่มี network): ล้มกลางทางแล้วรันซ้ำต้องไม่โพสต์ซ้ำ"""
import contextlib
import io
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

import requests

from scripts import fb_post, release_gate, schedule_batch
from scripts.pack_layout import image_names

TOKEN = "SECRETTOKEN"


class _Resp:
    def __init__(self, body, code=200):
        self._b, self.status_code, self.content = body, code, b"1"

    def json(self):
        return self._b


class FakePage:
    """Page ปลอมที่จำโพสต์ไว้ข้ามรอบ; ตั้ง flag เพื่อจำลองความล้มเหลว"""
    def __init__(self):
        self.posts, self.labelled, self.feed_calls = [], [], 0
        self.feed_mode = {}        # message marker -> "lost" (รับแล้ว response หาย) | "reject"
        self.label_fail = self.offline = False

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get(self, url, params=None, timeout=0):
        if self.offline:
            raise requests.ConnectionError(f"Max retries exceeded: {url}?access_token={params['access_token']}&x=1")
        if url.endswith("/scheduled_posts"):
            return _Resp({"data": self.posts})
        return _Resp({"access_token": params["access_token"]})

    def post(self, url, data=None, files=None, timeout=0, **kw):
        if url.endswith("/photos"):
            return _Resp({"id": "PHOTO"})
        if url.endswith("/feed"):
            self.feed_calls += 1
            mode = next((m for k, m in self.feed_mode.items() if k in data["message"]), None)
            if mode == "reject":
                return _Resp({"error": {"message": "temporary"}}, 400)
            media = json.loads(data["attached_media"])
            post = {"id": f"P_{len(self.posts) + 1}", "message": data["message"],
                    "scheduled_publish_time": int(data["scheduled_publish_time"]),
                    "attachments": {"data": [{"subattachments": {"data": [{} for _ in media]}}]}}
            self.posts.append(post)
            if mode == "lost":
                raise requests.Timeout("read timed out")
            return _Resp({"id": post["id"]})
        if self.label_fail:
            raise requests.Timeout("read timed out")
        self.labelled.append(url.rsplit("/", 1)[1])
        return _Resp({"success": True})


class ScheduleBatchTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cwd = os.getcwd()
        os.chdir(tmp.name)  # กฎโพสต์อ่าน output/... แบบ relative
        self.addCleanup(os.chdir, cwd)
        day = (datetime.now(fb_post.TZ) + timedelta(days=2)).strftime("%Y-%m-%d")
        self.a = self._pkg(f"{day}_1200-a", "11111111111", "alpha")
        self.b = self._pkg(f"{day}_1930-b", "22222222222", "beta")
        self.page = FakePage()

    def _pkg(self, name, item, word):
        p = Path("output/ready-to-post") / name
        (p / "annotated").mkdir(parents=True)
        link = f"https://s.shopee.co.th/{word}"
        (p / "post.json").write_text(json.dumps({"caption": f"{word} {link}", "affiliate_link": link, "item_id": item}))
        (p / "product.json").write_text(json.dumps({
            "item_id": item, "sub_id": f"STPPicks-Fan-{item}-FB20261214-A",
            "offer_live_check": {"item_id": item, "in_stock": True,
                                 "checked_at": datetime.now(fb_post.TZ).isoformat()}}))
        for n in image_names(p):
            (p / "annotated" / n).write_bytes(b"x")
        release_gate.approve_images(p)
        return p

    def _run(self, *flags):
        out = io.StringIO()
        with mock.patch.object(fb_post, "load_env", return_value={"FB_PAGE_ID": "PG", "FB_PAGE_TOKEN": TOKEN}), \
                mock.patch("requests.Session", return_value=self.page), contextlib.redirect_stdout(out):
            code = schedule_batch.main([str(self.a), str(self.b), *flags])
        text = out.getvalue()
        self.assertLessEqual(len(text.splitlines()), schedule_batch.MAX_LINES)
        return code, text

    def _data(self, pkg):
        return json.loads((pkg / "post.json").read_text())

    def test_dry_run_is_default_and_touches_nothing(self):
        before = self._data(self.a)
        with mock.patch("requests.Session", side_effect=AssertionError("network")):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = schedule_batch.main([str(self.a), str(self.b)])
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("dry-run", out.getvalue())
        self.assertEqual(self._data(self.a), before)

    def test_live_schedules_labels_verifies_and_rerun_creates_nothing(self):
        code, text = self._run("--live")
        self.assertEqual(code, 0, text)
        self.assertEqual((self.page.feed_calls, self.page.labelled), (2, ["P_1", "P_2"]))
        self.assertNotIn("fb_ai_label_pending", self._data(self.a))
        code, text = self._run("--live")
        self.assertEqual(code, 0, text)
        self.assertEqual((self.page.feed_calls, len(self.page.labelled)), (2, 2))

    def test_lost_response_on_second_post_of_the_day_is_recovered(self):
        self.page.feed_mode = {"beta": "lost"}
        code, text = self._run("--live")
        self.assertEqual(code, 1, text)
        self.page.feed_mode = {}
        code, text = self._run("--live")
        self.assertEqual(code, 0, text)
        self.assertEqual((self.page.feed_calls, len(self.page.posts)), (2, 2))
        self.assertEqual(self._data(self.b)["fb_scheduled"]["photos"], "P_2")
        self.assertIn("P_2", self.page.labelled)

    def test_rejected_pack_is_retried_alone(self):
        self.page.feed_mode = {"beta": "reject"}
        code, text = self._run("--live")
        self.assertEqual(code, 1, text)
        self.assertIn("ผ่าน 1/2", text)
        self.page.feed_mode = {}
        code, text = self._run("--live")
        self.assertEqual(code, 0, text)
        self.assertEqual(len(self.page.posts), 2)

    def test_label_failure_is_retried_without_new_post(self):
        self.page.label_fail = True
        code, text = self._run("--live")
        self.assertEqual(code, 1, text)
        self.assertTrue(self._data(self.a)["fb_ai_label_pending"])
        self.page.label_fail = False
        code, text = self._run("--live")
        self.assertEqual(code, 0, text)
        self.assertEqual((self.page.feed_calls, self.page.labelled), (2, ["P_1", "P_2"]))

    def test_verify_reports_mismatch(self):
        self._run("--live")
        self.page.posts[0]["scheduled_publish_time"] += 60
        code, text = self._run("--live")
        self.assertEqual(code, 1, text)
        self.assertIn("ไม่ตรง", text)
        self.assertEqual(self.page.feed_calls, 2)

    def test_connection_error_never_leaks_token(self):
        self.page.offline = True
        code, text = self._run("--live")
        self.assertEqual(code, 1, text)
        logs = "".join(p.read_text() for p in Path("output/logs").glob("schedule_batch-*.log"))
        self.assertNotIn(TOKEN, text + logs)
        self.assertEqual(self.page.feed_calls, 0)


if __name__ == "__main__":
    unittest.main()
