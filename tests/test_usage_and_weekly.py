import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts import usage_stats as us
from scripts import weekly_report as wr

TZ = ZoneInfo("Asia/Bangkok")


def _assistant(ts, mid, out, sid="s1"):
    return json.dumps({"type": "assistant", "timestamp": ts, "sessionId": sid, "requestId": "r" + mid,
                       "message": {"id": mid, "usage": {"input_tokens": 10, "output_tokens": out,
                                                        "cache_creation_input_tokens": 5, "cache_read_input_tokens": 100}}})


class UsageStatsTest(unittest.TestCase):
    def test_claude_sessions_dedup_and_active_time(self):
        with tempfile.TemporaryDirectory() as d:
            proj = Path(d) / "-Users-x-stp-aff-post"
            proj.mkdir()
            other = Path(d) / "-Users-x-other"
            other.mkdir()
            lines = [_assistant("2026-12-10T01:00:00Z", "m1", 50), _assistant("2026-12-10T01:00:00Z", "m1", 50),
                     _assistant("2026-12-10T01:02:00Z", "m2", 20),
                     _assistant("2026-12-10T03:00:00Z", "m3", 1)]  # gap > idle ไม่นับ active
            (proj / "a.jsonl").write_text("\n".join(lines + ["not json"]), encoding="utf-8")
            (other / "b.jsonl").write_text(_assistant("2026-12-10T01:00:00Z", "z", 999), encoding="utf-8")
            rows = us.read_claude_sessions(Path(d))
            self.assertEqual(len(rows), 1)
            r = rows[0]
            self.assertEqual(r["output_tokens"], 71)  # m1 ซ้ำนับครั้งเดียว
            self.assertEqual(r["messages"], 3)
            self.assertEqual(r["active_s_est"], 120)
            self.assertEqual(r["day"], "2026-12-10")

    def test_run_log_stage_and_upsert_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            rl = Path(d) / "run.jsonl"
            rl.write_text("\n".join(json.dumps(x) for x in [
                {"ts": "2026-12-10T10:00:00+07:00", "command": "gen_images --run", "duration_s": 40, "status": 0, "tokens": 1000},
                {"ts": "2026-12-10T11:00:00+07:00", "command": "gen_images --run", "duration_s": 20, "status": 1, "tokens": None},
                {"ts": "2026-12-10T12:00:00+07:00", "command": "fb_post", "duration_s": 5, "status": 0, "tokens": 0},
                {"ts": "2026-12-10T12:00:00+07:00", "command": "pipeline shortlist", "duration_s": 1, "status": 0, "tokens": 0},
            ]), encoding="utf-8")
            rows = us.read_run_log(rl)
            by = {r["stage"]: r for r in rows}
            self.assertEqual(by["gen"]["wall_s"], 60)
            self.assertEqual(by["gen"]["tokens"], 1000)
            self.assertEqual(by["gen"]["tokens_unknown_runs"], 1)
            self.assertEqual(by["gen"]["failed"], 1)
            self.assertIn("schedule", by)
            self.assertIn("prepare", by)
            log = Path(d) / "usage.jsonl"
            us.upsert_log(rows, log)
            n = us.upsert_log(rows, log)
            self.assertEqual(n, len(rows))

    def test_summarize_week(self):
        rows = [{"source": "claude_session", "session": "s", "day": "2026-12-09", "messages": 1, "active_s_est": 60,
                 "input_tokens": 1, "output_tokens": 2, "cache_creation_input_tokens": 3, "cache_read_input_tokens": 4},
                {"source": "claude_session", "session": "s", "day": "2026-12-10", "messages": 1, "active_s_est": 30,
                 "input_tokens": 1, "output_tokens": 2, "cache_creation_input_tokens": 3, "cache_read_input_tokens": 4}]
        s = us.summarize(rows, by="week", days=30, today=datetime(2026, 12, 11).date())
        self.assertEqual(len(s), 1)
        self.assertEqual(s[0]["claude_tokens"], 20)
        self.assertEqual(s[0]["claude_sessions"], 1)
        self.assertEqual(s[0]["claude_active_s_est"], 90)


class WeeklyReportTest(unittest.TestCase):
    def test_reel_time_keeps_old_posts_at_2200(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for day in ("2026-12-17", "2026-12-18"):
                p = root / "output" / "published" / f"{day}_1200-reel"
                p.mkdir(parents=True)
                (p / "product.json").write_text(json.dumps({
                    "item_id": day, "video_sub_id": f"STPPicks-Home-12345678901-FB{day.replace('-', '')}-V"}))
                (p / "post.json").write_text(json.dumps({"fb_scheduled": {"reel": "reel-id"}}))
            posts = wr.load_posts(root, now=datetime(2026, 12, 19, 9, tzinfo=TZ), days=3)
            by_day = {p["when"].date().isoformat(): p["video_when"].strftime("%H:%M") for p in posts}
            self.assertEqual(by_day, {"2026-12-17": "22:00", "2026-12-18": "20:30"})

    def _pack(self, root, folder, item, sub, fb_id, hook="hook"):
        p = root / "output" / "published" / folder
        p.mkdir(parents=True)
        (p / "product.json").write_text(json.dumps({"item_id": item, "name": "สินค้า", "affiliate_sub_id": sub}))
        (p / "post.json").write_text(json.dumps({"caption": f"{hook}\nพิกัด : x", "fb_scheduled": {"photos": fb_id}}))

    def test_report_ab_clicks_and_exclusions(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self._pack(root, "2026-12-09_1200-a", "11111111111", "STPPicks-Home-11111111111-FB20261209-A", "p1")
            self._pack(root, "2026-12-09_2100-b", "22222222222", "STPPicks-Home-22222222222-FB20261209-B", "p2")
            (root / "click-reports").mkdir()
            (root / "click-reports" / "r.csv").write_text(
                "รหัสคลิก,เวลาคลิก,ภาค,Sub_id,อ้างอิง\n"
                "c1,2026-12-09 13:00:00,TH,STPPicks-Home-11111111111-FB20261209-A--,Facebook\n"
                "c1,2026-12-09 13:00:00,TH,STPPicks-Home-11111111111-FB20261209-A--,Facebook\n"
                "c2,2026-12-09 22:00:00,TH,STPPicks-Home-22222222222-FB20261209-B--,Others\n"
                "c3,2026-11-01 22:00:00,TH,STPPicks-Home-22222222222-FB20261209-B--,Others\n", encoding="utf-8-sig")
            (root / "data").mkdir()
            (root / "data" / "fb_insights.json").write_text(json.dumps({"p1": {"views": 500, "reactions": 7}}))
            now = datetime(2026, 12, 11, 9, 0, tzinfo=TZ)
            self.assertEqual(wr.run(days=7, root=root, now=now), 0)
            md = (root / "output" / "reports" / "weekly-2026-12-11.md").read_text(encoding="utf-8")
            self.assertIn("2 โพสต์", md)
            self.assertIn("2 คลิก", md)  # dup c1 และคลิกนอกช่วงไม่นับ
            self.assertIn("คนอื่น(FB หลังโพสต์) **1**", md)  # c2 เป็น Others
            self.assertIn("500", md)
            self.assertIn("ยังสรุปว่าฝั่งไหนดีกว่าไม่ได้", md)
            self.assertIn("ไม่มี insights", md)  # p2 ไม่มี insights
            self.assertNotIn("significant", md.lower())

    def test_orders_exclusion(self):
        perf = {"1": {"orders": 2}, "2": {"orders": 1}}
        ex = {"orders": [{"item_id": "1", "orders": 1, "note": "mouse"}, {"item_id": "9", "orders": 5}]}
        self.assertEqual(wr.orders_organic(perf, ex, {"1", "2"}), (2, 1))
        self.assertEqual(wr.orders_organic(perf, {}, set()), (0, 0))

    def test_fetch_failsoft_and_no_token_in_cache(self):
        class R:
            content = b"x"
            def __init__(s, j): s._j = j
            def json(s): return s._j

        class S:
            def get(s, url, **kw):
                if url.endswith("/insights"):
                    return R({"error": {"message": "x"}} if kw["params"]["metric"] == "post_media_view"
                             else {"data": [{"values": [{"value": 42}]}]})
                if "access_token" in kw["params"] and kw["params"].get("fields") == "access_token":
                    return R({})
                return R({"reactions": {"summary": {"total_count": 3}}, "comments": {"summary": {"total_count": 1}}})

        with tempfile.TemporaryDirectory() as d:
            cache = Path(d) / "c.json"
            posts = [{"fb_id": "p1"}, {"fb_id": None}]
            env = {"FB_PAGE_ID": "1", "FB_PAGE_TOKEN": "SECRET", "FB_GRAPH_VERSION": "v27.0"}
            data = wr.fetch_insights(posts, cache, session=S(), env=env)
            self.assertEqual(data["p1"]["views"], 42)
            self.assertEqual(data["p1"]["views_metric"], "post_impressions_unique")
            self.assertEqual(data["p1"]["reactions"], 3)
            self.assertNotIn("SECRET", cache.read_text())


if __name__ == "__main__":
    unittest.main()


class DailyReportTest(unittest.TestCase):
    def test_daily_writes_daily_file_with_usage(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            now = datetime(2026, 12, 11, 8, 0, tzinfo=TZ)
            from unittest import mock
            with mock.patch("scripts.usage_stats.run", return_value="STATS"):
                self.assertEqual(wr.run(root=root, now=now, daily=True, usage=True), 0)
            md = (root / "output" / "reports" / "daily-2026-12-11.md").read_text(encoding="utf-8")
            self.assertIn("สรุปรายวัน", md)
            self.assertIn("STATS", md)


class ClickClassTest(unittest.TestCase):
    def test_classify(self):
        when = datetime(2026, 12, 10, 12, 0, tzinfo=TZ)
        mk = lambda h, ref="Facebook": {"t": datetime(2026, 12, 10, h, 30, tzinfo=TZ), "ref": ref}
        rng = [{"start": "2026-12-10 14:00", "end": "2026-12-10 15:00"}, {"start": "bad"}]
        self.assertEqual(wr.classify_click(mk(11), when, rng), "pre")
        self.assertEqual(wr.classify_click(mk(13, "Others"), when, rng), "other")
        self.assertEqual(wr.classify_click(mk(13), when, rng), "real")
        self.assertEqual(wr.classify_click(mk(14), when, rng), "self")
        self.assertEqual(wr.classify_click(mk(13), None, rng), "other")


class NotifyTextTest(unittest.TestCase):
    def test_text(self):
        posts = [{"views": 310, "clicks": 2, "variant": "A"}, {"views": None, "clicks": 1, "variant": "B"}]
        self.assertEqual(wr.notify_text(posts), "2 โพสต์ | views 310 | คลิกคนอื่น 3 (A 2 / B 1)")
        self.assertEqual(wr.notify_text([{"views": None, "clicks": 0, "variant": "-"}]), "1 โพสต์ | views - | คลิกคนอื่น 0 (A 0 / B 0)")
        self.assertEqual(wr.notify_text([]), "ไม่มีโพสต์ในช่วงนี้")
