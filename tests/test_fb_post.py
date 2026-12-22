import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from scripts import fb_post

NOW = datetime(2026, 12, 10, 20, 0, tzinfo=fb_post.TZ)


def _pkg(root: Path, name="2026-12-14_1200-x") -> Path:
    p = root / name
    (p / "annotated").mkdir(parents=True)
    for n in ("02-b.png", "01-a.png"):
        (p / "annotated" / n).write_bytes(b"x")
    (p / "post.json").write_text(json.dumps({"caption": "hi https://s.shopee.co.th/x",
                                             "affiliate_link": "https://s.shopee.co.th/x"}), encoding="utf-8")
    return p


class FakeResp:
    def __init__(self, body, status=200):
        self._b, self.status_code, self.content = body, status, b"1"

    def json(self):
        return self._b


class FbPostTest(unittest.TestCase):
    def test_photo_plan(self):
        with tempfile.TemporaryDirectory() as d:
            plan = fb_post.photo_plan(_pkg(Path(d)), "111", "v27.0", now=NOW)
            self.assertEqual([Path(u["file"]).name for u in plan["uploads"]], ["01-a.png", "02-b.png"])
            self.assertEqual(plan["feed"]["data"]["unpublished_content_type"], "SCHEDULED")
            self.assertEqual(plan["scheduled_local"], "2026-12-14T12:00:00+07:00")
            self.assertIn("/v27.0/111/feed", plan["feed"]["url"])

    def test_requires_link_in_caption(self):
        with tempfile.TemporaryDirectory() as d:
            pkg = _pkg(Path(d))
            (pkg / "post.json").write_text(json.dumps({"caption": "no link", "affiliate_link": "https://s.shopee.co.th/x"}))
            with self.assertRaises(ValueError):
                fb_post.photo_plan(pkg, "1", "v27.0", now=NOW)

    def test_window(self):
        with self.assertRaises(ValueError):
            fb_post.check_window(NOW, now=NOW)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                fb_post.photo_plan(_pkg(Path(d), "2027-02-14_1200-x"), "1", "v27.0", now=NOW)

    def test_reel_plan_time_override(self):
        with tempfile.TemporaryDirectory() as d:
            pkg = _pkg(Path(d))
            v = pkg / "v.mp4"
            v.write_bytes(b"abc")
            with self.assertRaises(ValueError):  # ไม่มีลิงก์ -V = fail closed
                fb_post.reel_plan(pkg, v, "1", "v27.0", "22:00", now=NOW)
            (pkg / "product.json").write_text(json.dumps({
                "item_id": "12345678901", "affiliate_link": "https://s.shopee.co.th/x",
                "video_affiliate_link": "https://s.shopee.co.th/vv",
                "video_sub_id": "STPPicks-Fan-12345678901-FB20261214-V"}), encoding="utf-8")
            plan = fb_post.reel_plan(pkg, v, "1", "v27.0", "22:00", now=NOW)
            self.assertEqual(plan["scheduled_local"], "2026-12-14T22:00:00+07:00")
            self.assertEqual(plan["finish"]["data"]["video_state"], "SCHEDULED")
            self.assertIn("https://s.shopee.co.th/vv", plan["finish"]["data"]["description"])
            self.assertNotIn("https://s.shopee.co.th/x", plan["finish"]["data"]["description"])

    def test_reel_rejects_non_video_sub_id(self):
        with tempfile.TemporaryDirectory() as d:
            pkg = _pkg(Path(d))
            (pkg / "product.json").write_text(json.dumps({
                "item_id": "12345678901", "affiliate_link": "https://s.shopee.co.th/x",
                "video_affiliate_link": "https://s.shopee.co.th/vv",
                "video_sub_id": "STPPicks-Fan-12345678901-FB20261214-A"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                fb_post.reel_caption(pkg)

    def test_run_photos_masks_token_in_error(self):
        with tempfile.TemporaryDirectory() as d:
            plan = fb_post.photo_plan(_pkg(Path(d)), "1", "v27.0", now=NOW)
            s = mock.Mock()
            s.post.side_effect = [FakeResp({"id": "p1"}), FakeResp({"id": "p2"}),
                                  FakeResp({"error": {"message": "bad SECRETTOKEN"}}, 400)]
            with self.assertRaises(RuntimeError) as cm:
                fb_post.run_photos(plan, "SECRETTOKEN", s)
            self.assertNotIn("SECRETTOKEN", str(cm.exception))
            feed_data = s.post.call_args_list[2].kwargs["data"]
            self.assertEqual(json.loads(feed_data["attached_media"]), [{"media_fbid": "p1"}, {"media_fbid": "p2"}])

    def test_resolve_page_token(self):
        s = mock.Mock()
        s.get.return_value = FakeResp({"access_token": "PAGE", "id": "1"})
        self.assertEqual(fb_post.resolve_page_token(s, "USER", "1", "v27.0"), "PAGE")
        s.get.return_value = FakeResp({"error": {"message": "x"}}, 400)
        with self.assertRaises(RuntimeError):  # ห้าม fallback เงียบๆ ไปใช้ user token
            fb_post.resolve_page_token(s, "USER", "1", "v27.0")

    def test_image_order_from_post_json_and_manual_pending(self):
        with tempfile.TemporaryDirectory() as d:
            pkg = _pkg(Path(d))
            post = pkg / "post.json"
            post.write_text(json.dumps({"caption": "hi https://s.shopee.co.th/x", "affiliate_link": "https://s.shopee.co.th/x",
                                        "image_paths": ["annotated/02-b.png", "annotated/01-a.png"]}))
            plan = fb_post.photo_plan(pkg, "1", "v27.0", now=NOW)
            self.assertEqual([Path(u["file"]).name for u in plan["uploads"]], ["02-b.png", "01-a.png"])
            fb_post.record_scheduled(pkg, "photos", "1_2")
            self.assertEqual(fb_post.manual_pending([Path(d)]), [])
            self.assertEqual(json.loads(post.read_text())["fb_scheduled"], {"photos": "1_2"})

    def test_run_photos_sets_ai_label_after_feed(self):
        with tempfile.TemporaryDirectory() as d:
            pkg = _pkg(Path(d))
            plan = fb_post.photo_plan(pkg, "1", "v27.0", now=NOW)
            s = mock.Mock()
            s.post.side_effect = [FakeResp({"id": "p1"}), FakeResp({"id": "p2"}),
                                  FakeResp({"id": "1_9"}), FakeResp({"success": True})]
            res = fb_post.run_photos(plan, "T", s)
            last = s.post.call_args_list[3]
            self.assertTrue(last.args[0].endswith("/v27.0/1_9"))
            self.assertEqual(last.kwargs["data"]["is_ai_generated"], "true")
            self.assertTrue(res["ai_label"])
            fb_post.record_scheduled(pkg, "photos", "1_9")
            self.assertEqual(json.loads((pkg / "post.json").read_text())["fb_manual_pending"], [])


if __name__ == "__main__":
    unittest.main()


class PostingRulesTest(unittest.TestCase):
    def _mk(self, root, name, item="1", cap="hello\n\nพิกัดสินค้า: x"):
        p = root / name
        p.mkdir(parents=True)
        (p / "post.json").write_text(json.dumps({"item_id": item, "caption": cap}), encoding="utf-8")
        (p / "product.json").write_text(json.dumps(
            {"item_id": item.zfill(8), "sub_id": f"STPPicks-Box-{item.zfill(8)}-FB20261215---"}), encoding="utf-8")
        return p

    def test_rules(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            dirs = (root / "a",)
            idx = root / "idx.json"
            idx.write_text("[]")
            me = self._mk(root / "a", "2026-12-15_1200-x", item="9", cap="new\n\nพิกัดสินค้า: y")
            self.assertEqual(fb_post.check_posting_rules(me, dirs, idx), [])
            self._mk(root / "a", "2026-12-15_2100-y", item="8", cap="other")
            self._mk(root / "a", "2026-12-15_0700-z", item="7", cap="other2")
            errs = fb_post.check_posting_rules(me, dirs, idx)
            self.assertTrue(any("ครบ 2" in e for e in errs))
            bad_time = self._mk(root / "b", "2026-12-20_1800-q", item="5", cap="q")
            self.assertTrue(any("12:00/19:30" in e for e in fb_post.check_posting_rules(bad_time, (root / "b",), idx)))
            evening = self._mk(root / "c", "2026-12-20_1930-q", item="6", cap="q2")
            self.assertEqual(fb_post.check_posting_rules(evening, (root / "c",), idx), [])
            old_slot = self._mk(root / "d", "2026-12-20_2100-q", item="4", cap="q3")  # ห้ามตั้ง 21:00 ใหม่
            self.assertTrue(any("12:00/19:30" in e for e in fb_post.check_posting_rules(old_slot, (root / "d",), idx)))

    def test_repost_within_14_days(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            idx = root / "idx.json"
            idx.write_text(json.dumps([{"item_id": "9", "posted_date": "2026-12-05"}]))
            self._mk(root / "a", "2026-12-10_1200-old", item="3", cap="same text\n\nพิกัดสินค้า: old")
            me = self._mk(root / "b", "2026-12-15_1200-x", item="9", cap="same text\n\nพิกัดสินค้า: new")
            errs = fb_post.check_posting_rules(me, (root / "a", root / "b"), idx)
            self.assertTrue(any("published_index" in e for e in errs))
            self.assertTrue(any("caption ซ้ำ" in e for e in errs))


class FailClosedTest(unittest.TestCase):
    def test_page_day_count_raises_on_error(self):
        s = mock.Mock()
        s.get.return_value = FakeResp({"error": {"message": "token expired"}}, 400)
        with self.assertRaises(RuntimeError):
            fb_post.page_day_count(s, "T", "1", "v27.0", NOW)

    def test_find_scheduled_by_caption(self):
        s = mock.Mock()
        s.get.return_value = FakeResp({"data": [{"id": "9_1", "message": "hello world"}]})
        self.assertEqual(fb_post.find_scheduled_by_caption(s, "T", "1", "v27.0", "hello world"), "9_1")
        self.assertIsNone(fb_post.find_scheduled_by_caption(s, "T", "1", "v27.0", "other"))


class ReplacesFlagTest(unittest.TestCase):
    """--replaces: ข้าม guard เฉพาะ pack/โพสต์เก่าที่ระบุ; ไม่ส่ง flag = พฤติกรรมเดิม"""

    def _mk(self, root, name, item, cap, fb=None):
        p = root / name
        p.mkdir(parents=True)
        d = {"item_id": item, "caption": cap}
        if fb:
            d["fb_scheduled"] = {"photos": fb}
        (p / "post.json").write_text(json.dumps(d), encoding="utf-8")
        (p / "product.json").write_text(json.dumps(
            {"item_id": item.zfill(8), "sub_id": f"STPPicks-Box-{item.zfill(8)}-FB20261218---"}), encoding="utf-8")
        return p

    def test_skips_only_replaced_pack(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            idx = root / "idx.json"
            idx.write_text("[]")
            old = self._mk(root / "sched", "2026-12-18_1200-x", "9", "same\n\nพิกัดสินค้า: o", fb="OLD_1")
            self._mk(root / "sched", "2026-12-18_2100-y", "8", "other", fb="OLD_2")
            me = self._mk(root / "ba", "2026-12-18_1200-x", "9", "same\n\nพิกัดสินค้า: n")
            dirs = (root / "sched", root / "ba")
            errs = fb_post.check_posting_rules(me, dirs, idx)
            self.assertTrue(any("สินค้าเดียวกัน" in e for e in errs))  # พฤติกรรมเดิมไม่เปลี่ยน
            self.assertEqual(fb_post.check_posting_rules(me, dirs, idx, replaces="OLD_1"), [])
            self.assertTrue(old.exists())

    def test_unknown_replaces_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            idx = root / "idx.json"
            idx.write_text("[]")
            me = self._mk(root / "ba", "2026-12-18_1200-x", "9", "c")
            errs = fb_post.check_posting_rules(me, (root / "ba",), idx, replaces="NOPE")
            self.assertTrue(any("ไม่พบ pack" in e for e in errs))

    def test_replaces_does_not_hide_other_same_day_post(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            idx = root / "idx.json"
            idx.write_text("[]")
            self._mk(root / "sched", "2026-12-18_1200-x", "9", "a", fb="OLD_1")
            self._mk(root / "sched", "2026-12-18_2100-y", "8", "b", fb="OLD_2")
            self._mk(root / "sched", "2026-12-18_0900-z", "7", "c", fb="OLD_3")
            me = self._mk(root / "ba", "2026-12-18_1200-q", "5", "d")
            errs = fb_post.check_posting_rules(me, (root / "sched", root / "ba"), idx, replaces="OLD_1")
            self.assertTrue(any("ครบ 2" in e for e in errs))

    def test_page_day_count_excludes_replaced(self):
        when = datetime(2026, 12, 18, 12, 0, tzinfo=fb_post.TZ)
        ts = int(when.timestamp())
        data = {"data": [{"id": "OLD_1", "scheduled_publish_time": ts}, {"id": "OLD_2", "scheduled_publish_time": ts + 3600 * 9}]}
        s = mock.Mock()
        s.get.return_value = FakeResp(data)
        self.assertEqual(fb_post.page_day_count(s, "T", "1", "v27.0", when), 2)
        self.assertEqual(fb_post.page_day_count(s, "T", "1", "v27.0", when, exclude_id="OLD_1"), 1)
        with self.assertRaises(RuntimeError):
            fb_post.page_day_count(s, "T", "1", "v27.0", when, exclude_id="MISSING")

    def test_multiple_replaces(self):
        when = datetime(2026, 12, 18, 21, 0, tzinfo=fb_post.TZ)
        ts = int(when.timestamp())
        data = {"data": [{"id": "OLD_1", "scheduled_publish_time": ts - 9 * 3600},
                         {"id": "OLD_2", "scheduled_publish_time": ts},
                         {"id": "NEW_1", "scheduled_publish_time": ts - 9 * 3600}]}
        s = mock.Mock()
        s.get.return_value = FakeResp(data)
        self.assertEqual(fb_post.page_day_count(s, "T", "1", "v27.0", when, exclude_id=["OLD_1", "OLD_2"]), 1)
        with self.assertRaises(RuntimeError):
            fb_post.page_day_count(s, "T", "1", "v27.0", when, exclude_id=["OLD_1", "MISSING"])

    def test_multiple_replaces_local_guard(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            idx = root / "idx.json"
            idx.write_text("[]")
            self._mk(root / "sched", "2026-12-18_1200-x", "9", "a", fb="OLD_1")
            self._mk(root / "sched", "2026-12-18_2100-y", "8", "b", fb="OLD_2")
            me = self._mk(root / "ba", "2026-12-18_1930-y", "8", "b2")  # ตั้งใหม่ได้เฉพาะ slot ปัจจุบัน
            dirs = (root / "sched", root / "ba")
            self.assertTrue(fb_post.check_posting_rules(me, dirs, idx, replaces=["OLD_2"]) == [])
            self.assertEqual(fb_post.check_posting_rules(me, dirs, idx, replaces=["OLD_2", "OLD_1"]), [])
            self.assertTrue(any("ไม่พบ pack" in e for e in fb_post.check_posting_rules(me, dirs, idx, replaces=["OLD_2", "NOPE"])))
