import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import drive_sync
from scripts.prepare_assets import IMAGE_NAMES


def make_pack(root: Path, name="2026-12-20_1200-test", *, images=True, post_date="2026-12-20", sub="ready-to-post") -> Path:
    pack = root / sub / name
    (pack / "generated").mkdir(parents=True)
    if images:
        for n in IMAGE_NAMES:
            (pack / "generated" / n).write_bytes(b"x")
    (pack / "product.json").write_text(json.dumps({"target_post_date": post_date, "video_recommended": True}),
                                       encoding="utf-8")
    return pack


class SyncPackTest(unittest.TestCase):
    def test_uploads_four_images_in_order_to_pack_subfolder(self):
        calls = []

        def runner(argv, **k):
            calls.append(argv)
            return SimpleNamespace(returncode=0, stderr="")
        with tempfile.TemporaryDirectory() as t:
            r = drive_sync.sync_pack(make_pack(Path(t)), runner=runner, base="gd:f")
        self.assertTrue(r["ok"])
        self.assertEqual(r["uploaded"][:4], list(IMAGE_NAMES))
        self.assertEqual([c[-1] for c in calls][:4], [f"gd:f/1-todo/2026-12-20_1200-test/{n}" for n in IMAGE_NAMES])
        self.assertTrue(all(c[:2] == ["rclone", "copyto"] for c in calls))

    def test_only_pre_overlay_images_uploaded(self):
        calls = []
        with tempfile.TemporaryDirectory() as t:
            pack = make_pack(Path(t))
            (pack / "annotated").mkdir()
            drive_sync.sync_pack(pack, runner=lambda a, **k: calls.append(a) or SimpleNamespace(returncode=0, stderr=""), base="gd:f")
        self.assertTrue(all("/generated/" in c[2] for c in calls[:4]))

    def test_prompt_and_reel_caption_uploaded(self):
        sent = {}

        def runner(argv, **k):
            sent[argv[-1].rsplit("/", 1)[-1]] = Path(argv[2]).read_text(encoding="utf-8") if Path(argv[2]).exists() else ""
            return SimpleNamespace(returncode=0, stderr="")
        with tempfile.TemporaryDirectory() as t:
            pack = make_pack(Path(t))
            (pack / "caption.txt").write_text("hook\n• a\n", encoding="utf-8")
            r = drive_sync.sync_pack(pack, runner=runner, base="gd:f")
        self.assertTrue(r["ok"])
        self.assertIn("prompt.txt", r["uploaded"])   # pack layout เก่ายังใช้ prompt.txt เดิม
        self.assertIn("reel-caption.txt", r["uploaded"])
        self.assertIn("shopee-caption.txt", r["uploaded"])
        self.assertIn("hook", sent["reel-caption.txt"])

    def test_missing_image_fails_soft(self):
        with tempfile.TemporaryDirectory() as t:
            r = drive_sync.sync_pack(make_pack(Path(t), images=False), runner=lambda *a, **k: self.fail("no call"), base="gd:f")
        self.assertFalse(r["ok"])
        self.assertIn("missing", r["error"])

    def test_rclone_error_and_timeout_fail_soft(self):
        with tempfile.TemporaryDirectory() as t:
            pack = make_pack(Path(t))
            bad = drive_sync.sync_pack(pack, runner=lambda *a, **k: SimpleNamespace(returncode=1, stderr="auth expired"), base="gd:f")

            def slow(*a, **k):
                raise subprocess.TimeoutExpired("rclone", 1)
            slow_r = drive_sync.sync_pack(pack, runner=slow, base="gd:f")
        self.assertFalse(bad["ok"]); self.assertIn("auth expired", bad["error"])
        self.assertFalse(slow_r["ok"]); self.assertEqual(slow_r["error"], "TimeoutExpired")

    def test_dest_base_from_env(self):
        from unittest.mock import patch
        with patch.dict("os.environ", {"DRIVE_REMOTE": "mydrive:", "DRIVE_FOLDER": "/flow/"}):
            self.assertEqual(drive_sync.dest_base(), "mydrive:flow")


class ShortCaptionTest(unittest.TestCase):
    CAP = "กุญแจหายทีไร ต้องหาทั้งบ้าน\n\nhoco ติดตามกุญแจ เชื่อม Find My ได้\nแบตอยู่ได้ 9 เดือน\n\n#STPPicks #GPS #กุญแจ #ของมันต้องมี #ShopeeAffiliate\nพิกัดสินค้า: https://s.shopee.co.th/x"

    def test_short_with_link(self):
        out = drive_sync.short_reel_caption(self.CAP, "https://s.shopee.co.th/v")
        self.assertEqual(out.splitlines()[0], "กุญแจหายทีไร ต้องหาทั้งบ้าน")
        self.assertIn("#STPPicks #GPS #กุญแจ", out)
        self.assertNotIn("ShopeeAffiliate", out)
        self.assertTrue(out.rstrip().endswith("https://s.shopee.co.th/v"))
        self.assertNotIn("/x", out)
        self.assertLessEqual(len(out.splitlines()), 7)

    def test_no_link_warns(self):
        self.assertIn("ยังไม่มีลิงก์ -V", drive_sync.short_reel_caption(self.CAP, ""))


class SyncPacksTest(unittest.TestCase):
    def test_notifies_success_and_failure_once_each(self):
        sent = []
        with tempfile.TemporaryDirectory() as t:
            good, bad = make_pack(Path(t), "a"), make_pack(Path(t), "b", images=False)
            s = drive_sync.sync_packs([good, bad], notify_fn=lambda *a, **k: sent.append(a),
                                      runner=lambda *a, **k: SimpleNamespace(returncode=0, stderr=""))
        self.assertEqual((s["ok"], list(s["failed"])), (["a"], ["b"]))
        self.assertEqual(len(sent), 2)

    def test_notify_exception_does_not_raise(self):
        def boom(*a, **k):
            raise RuntimeError("ntfy down")
        with tempfile.TemporaryDirectory() as t:
            s = drive_sync.sync_packs([make_pack(Path(t))], notify_fn=boom,
                                      runner=lambda *a, **k: SimpleNamespace(returncode=0, stderr=""))
        self.assertIn("error", s)

    def test_dry_run_sends_no_notification(self):
        sent = []
        with tempfile.TemporaryDirectory() as t:
            drive_sync.sync_packs([make_pack(Path(t))], notify_fn=lambda *a, **k: sent.append(a), dry_run=True,
                                  runner=lambda *a, **k: SimpleNamespace(returncode=0, stderr=""))
        self.assertEqual(sent, [])


class PendingTest(unittest.TestCase):
    def test_window_and_dirs(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            a = make_pack(root, "a", post_date="2026-12-15")
            b = make_pack(root, "b", post_date="2026-12-16", sub="scheduled")
            make_pack(root, "old", post_date="2026-12-01")
            make_pack(root, "far", post_date="2027-01-30")
            got = drive_sync.pending_packs(root, days=7, today=date(2026, 12, 14))
        self.assertEqual([p.name for p in got], ["a", "b"])


def fake_drive(listing="", code=0):
    """runner ปลอม: lsf คืน listing ; คำสั่งอื่นสำเร็จ ; เก็บ argv ไว้ตรวจ"""
    calls = []

    def runner(argv, **k):
        calls.append(argv)
        if argv[1] == "lsf":
            return SimpleNamespace(returncode=code, stdout=listing, stderr="boom" if code else "")
        return SimpleNamespace(returncode=0, stdout="", stderr="")
    return runner, calls


def moves(calls):
    return [(c[2], c[3]) for c in calls if c[1] == "moveto"]


LISTING = """1-todo/
1-todo/a/
1-todo/a/meta/
1-todo/a/meta/clip.MP4
1-todo/a/extra/
1-todo/b/
1-todo/b/extra/x.mp4
1-todo/b/flow/prompt.txt
2-ready/
2-ready/c/
_done/
_done/d/
2026-12-30_1200-old/
2026-12-01_1200-past/
2026-12-01_1200-clip/
2026-12-01_1200-clip/v.mov
"""


class StatusFolderTest(unittest.TestCase):
    def test_remote_state_locates_packs_and_clips(self):
        where, clips = drive_sync.remote_state(runner=fake_drive(LISTING)[0], base="gd:f")
        self.assertEqual((where["a"], where["b"], where["c"], where["d"]), ("1-todo", "1-todo", "2-ready", "_done"))
        self.assertEqual(where["2026-12-30_1200-old"], "")
        self.assertEqual(set(clips), {"a", "2026-12-01_1200-clip"})
        self.assertEqual(clips["a"], {"meta": ["clip.MP4"]})

    def test_missing_folder_is_empty_but_auth_error_raises(self):
        self.assertEqual(drive_sync.remote_state(runner=fake_drive(code=3)[0], base="gd:f"), ({}, {}))
        with self.assertRaises(RuntimeError):
            drive_sync.remote_state(runner=fake_drive(code=1)[0], base="gd:f")

    def test_only_todo_with_final_moves_to_ready(self):
        runner, calls = fake_drive(LISTING.replace("1-todo/a/meta/clip.MP4\n", "1-todo/a/meta/clip.MP4\n1-todo/a/meta/final.mp4\n"))
        out = drive_sync.promote_ready(runner=runner, base="gd:f")
        self.assertEqual(out["built"], [])
        self.assertEqual(out["moved"], ["a"])
        self.assertEqual(moves(calls), [("gd:f/1-todo/a", "gd:f/2-ready/a")])

    def test_mark_done_from_any_status_and_skip_closed(self):
        runner, calls = fake_drive(LISTING)
        self.assertTrue(drive_sync.mark_done("c", runner=runner, base="gd:f")["moved"])
        self.assertFalse(drive_sync.mark_done("d", runner=runner, base="gd:f")["moved"])
        self.assertEqual(moves(calls), [("gd:f/2-ready/c", "gd:f/_done/c")])

    def test_sync_follows_current_folder_and_skips_done(self):
        runner, calls = fake_drive("2-ready/r/\n_done/d/\n")
        with tempfile.TemporaryDirectory() as t:
            packs = [make_pack(Path(t), n) for n in ("r", "d", "new")]
            s = drive_sync.sync_packs(packs, notify_fn=lambda *a, **k: None, runner=runner)
        self.assertEqual(s["ok"], ["r", "new"])
        targets = [c[3] for c in calls if c[1] == "copyto"]
        self.assertTrue(any("/2-ready/r/" in x for x in targets))
        self.assertTrue(any("/1-todo/new/" in x for x in targets))
        self.assertFalse(any("/d/" in x for x in targets))

    def test_listing_failure_uploads_nothing(self):
        runner, calls = fake_drive(code=1)
        with tempfile.TemporaryDirectory() as t:
            s = drive_sync.sync_packs([make_pack(Path(t))], notify_fn=lambda *a, **k: None, runner=runner)
        self.assertIn("error", s)
        self.assertFalse([c for c in calls if c[1] == "copyto"])

    def test_non_reel_pack_is_skipped(self):
        runner, calls = fake_drive()
        with tempfile.TemporaryDirectory() as t:
            pack = make_pack(Path(t), "n")
            (pack / "product.json").write_text("{}", encoding="utf-8")
            s = drive_sync.sync_packs([pack], notify_fn=lambda *a, **k: None, runner=runner)
        self.assertEqual((s["skipped"], calls), (["n"], []))

    def test_migrate_lists_by_default_and_moves_only_with_apply(self):
        runner, calls = fake_drive(LISTING)
        plan = drive_sync.migrate(runner=runner, base="gd:f", today=date(2026, 12, 23))["plan"]
        self.assertEqual(plan, {"2026-12-01_1200-clip": "2-ready", "2026-12-01_1200-past": "_old",
                                "2026-12-30_1200-old": "1-todo"})
        self.assertEqual(moves(calls), [])
        drive_sync.migrate(runner=runner, base="gd:f", apply=True, today=date(2026, 12, 23))
        self.assertEqual(len(moves(calls)), 3)

    def test_recent_packs_looks_back_14_days_including_published(self):
        with tempfile.TemporaryDirectory() as t:
            make_pack(Path(t), "p", post_date="2026-12-15", sub="published")
            make_pack(Path(t), "o", post_date="2026-12-01", sub="published")
            got = drive_sync.recent_packs(Path(t), today=date(2026, 12, 23))
        self.assertEqual([p.name for p in got], ["p"])

    def test_housekeeping_marks_posted_and_uploads_late_reel_pick(self):
        from unittest.mock import patch
        runner, calls = fake_drive("1-todo/posted/\n")
        with tempfile.TemporaryDirectory() as t:
            posted = make_pack(Path(t), "posted", post_date="2026-12-20", sub="published")
            (posted / "caption.txt").write_text("hook one\n", encoding="utf-8")
            make_pack(Path(t), "late", post_date="2026-12-25", sub="scheduled")
            with patch.object(drive_sync, "fb_reel_hooks", return_value={drive_sync._hook("hook one")}), \
                    patch.object(drive_sync, "mark_done", return_value={"ok": True, "moved": True, "error": ""}):
                out = drive_sync.housekeeping(Path(t), runner=runner, today=date(2026, 12, 23),
                                              notify_fn=lambda *a, **k: None)
        self.assertEqual((out["done"], out["uploaded"], out["error"]), (["posted"], ["late"], ""))


class FinalClipTest(unittest.TestCase):
    LIST = "1-todo/a/\n1-todo/a/meta/clip.mp4\n2-ready/c/\n2-ready/c/flow/v.mov\n_done/d/\n_done/d/flow/clip.mp4\n"

    def test_builds_next_to_clip_with_flow_images_and_keeps_original(self):
        runner, calls = fake_drive(self.LIST)
        out = drive_sync.build_finals(runner=runner, base="gd:f", stitch_fn=lambda *a, **k: None)
        self.assertEqual(out["built"], ["a/meta", "c/flow"])
        sources = [c[2] for c in calls if c[1] == "copyto"]
        self.assertIn("gd:f/1-todo/a/flow/2-end.png", sources)
        targets = [c[3] for c in calls if c[1] == "copyto" and c[3].startswith("gd:")]
        self.assertEqual(targets, ["gd:f/1-todo/a/meta/final.mp4", "gd:f/2-ready/c/flow/final.mp4"])
        self.assertEqual(moves(calls), [])

    def test_two_shots_are_joined_without_stills(self):
        runner, calls = fake_drive("1-todo/a/\n1-todo/a/meta/shot2.mp4\n1-todo/a/meta/shot1.mp4\n")
        seen = []
        out = drive_sync.build_finals(runner=runner, base="gd:f",
                                      stitch_fn=lambda *a, **k: seen.append(k.get("shots")))
        self.assertEqual(out["built"], ["a/meta"])
        sources = [c[2] for c in calls if c[1] == "copyto" and not c[2].startswith("/")]
        self.assertEqual(sources, ["gd:f/1-todo/a/meta/shot1.mp4", "gd:f/1-todo/a/meta/shot2.mp4",
                                   "gd:f/1-todo/a/meta/edit.txt"])
        self.assertEqual(len(seen[0]), 2)

    def test_old_and_new_clips_without_shot_names_use_latest_only(self):
        runner, calls = fake_drive("1-todo/a/\n1-todo/a/meta/clip.mp4\n1-todo/a/meta/clip2.mp4\n")
        seen = []
        drive_sync.build_finals(runner=runner, base="gd:f", stitch_fn=lambda *a, **k: seen.append(k))
        sources = [c[2] for c in calls if c[1] == "copyto" and c[2].startswith("gd:") and c[2].endswith(".mp4")]
        self.assertEqual(sources, ["gd:f/1-todo/a/meta/clip2.mp4"])
        self.assertNotIn("shots", seen[0])

    def test_failed_stitch_stays_in_todo_with_reason(self):
        runner, calls = fake_drive("1-todo/a/\n1-todo/a/flow/clip.mp4\n")

        def boom(*a, **k):
            raise RuntimeError("ffmpeg: bad file")
        out = drive_sync.promote_ready(runner=runner, base="gd:f", stitch_fn=boom)
        self.assertEqual((out["moved"], out["failed"]), ([], {"a/flow": "ffmpeg: bad file"}))
        self.assertEqual(moves(calls), [])


class WatchTest(unittest.TestCase):
    CLIP = "1-todo/a/\n1-todo/a/flow/clip.mp4\n"

    def test_nothing_new_is_one_listing_only(self):
        runner, calls = fake_drive("1-todo/a/\n2-ready/b/\n2-ready/b/flow/clip.mp4\n2-ready/b/flow/final.mp4\n")
        with tempfile.TemporaryDirectory() as t:
            out = drive_sync.watch(Path(t), runner=runner, base="gd:f", stitch_fn=self.fail)
        self.assertEqual([c[1] for c in calls], ["lsf"])
        self.assertFalse(any(out.values()))

    def test_busy_lock_skips_without_touching_drive(self):
        runner, calls = fake_drive(self.CLIP)
        with tempfile.TemporaryDirectory() as t:
            with drive_sync._reel_lock(Path(t)):
                out = drive_sync.watch(Path(t), runner=runner, base="gd:f")
        self.assertEqual((out["skipped"], calls), ("busy", []))

    def test_bad_clip_is_tried_and_reported_once(self):
        tries, sent = [], []

        def boom(*a, **k):
            tries.append(1)
            raise RuntimeError("ffmpeg: bad file")
        with tempfile.TemporaryDirectory() as t:
            for _ in range(2):
                drive_sync.watch(Path(t), runner=fake_drive(self.CLIP)[0], base="gd:f", stitch_fn=boom,
                                 notify_fn=lambda *a, **k: sent.append(a))
        self.assertEqual((len(tries), len(sent)), (1, 1))

    def test_download_error_is_retried(self):
        calls = []

        def runner(argv, **k):
            calls.append(argv)
            if argv[1] == "lsf":
                return SimpleNamespace(returncode=0, stdout=self.CLIP, stderr="")
            return SimpleNamespace(returncode=1, stdout="", stderr="network")
        with tempfile.TemporaryDirectory() as t:
            for _ in range(2):
                drive_sync.watch(Path(t), runner=runner, base="gd:f", stitch_fn=self.fail, notify_fn=self.fail)
        self.assertEqual(sum(c[1] == "copyto" for c in calls), 2)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "no ffmpeg")
class StitchFfmpegTest(unittest.TestCase):
    def _run(self, *, audio: bool):
        from PIL import Image
        from scripts import reel_final
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            for n in ("s", "e"):
                Image.new("RGB", (64, 96), (10, 20, 30)).save(d / f"{n}.png")
            src = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=72x128:d=1"]
            src += ["-f", "lavfi", "-i", "sine=duration=1", "-shortest"] if audio else []
            subprocess.run(src + ["-pix_fmt", "yuv420p", str(d / "c.mp4")], check=True)
            before = (d / "c.mp4").read_bytes()
            reel_final.stitch(d / "s.png", d / "c.mp4", d / "e.png", d / "final.mp4")
            info = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                   "stream=codec_type,width,height:format=duration", "-of", "json",
                                   str(d / "final.mp4")], capture_output=True, text=True, check=True).stdout
            self.assertEqual((d / "c.mp4").read_bytes(), before)
        data = json.loads(info)
        self.assertEqual(sorted(s["codec_type"] for s in data["streams"]), ["audio", "video"])
        self.assertEqual([(s["width"], s["height"]) for s in data["streams"] if s["codec_type"] == "video"], [(1080, 1920)])
        self.assertAlmostEqual(float(data["format"]["duration"]), 5.0, delta=0.2)

    def test_clip_with_audio(self):
        self._run(audio=True)

    def test_silent_clip(self):
        self._run(audio=False)


class BaUploadLayoutTest(unittest.TestCase):
    def test_flow_and_meta_sets_are_self_contained(self):
        from unittest.mock import patch
        runner, calls = fake_drive()
        with tempfile.TemporaryDirectory() as t:
            pack = make_pack(Path(t))
            (pack / "images").mkdir()
            for n in ("1-problem", "2-product", "3-in-use", "4-result"):
                (pack / "images" / f"{n}.png").write_bytes(b"x")
            (pack / "product.json").write_text(json.dumps({"layout": "ba-v1"}), encoding="utf-8")
            with patch("scripts.video_prompt.build_ba", return_value=("", "a", "b")):
                r = drive_sync.sync_pack(pack, runner=runner, base="gd:f")
        self.assertTrue(r["ok"], r["error"])
        for name in ("flow/1-start.png", "flow/2-end.png", "flow/prompt.txt", "meta/1-start.png",
                     "meta/prompt.txt", "PHONE.txt"):
            self.assertIn(name, r["uploaded"])


class DrivePromptTest(unittest.TestCase):
    def _pack(self, root: Path, *, words: bool) -> Path:
        pack = make_pack(root)
        (pack / "brief.json").write_text(json.dumps({
            "hook": "ล้างจานเสร็จ ยังต้องเช็ดน้ำต่อ", "action_direction": "the plate goes DOWN into the slot",
            "shots": {"in_use": "a hand places a plate into the rack"}}), encoding="utf-8")
        if words:
            (pack / "words-ok.json").write_text(json.dumps({"lines": [
                "ล้างจานเสร็จ ยังต้องเช็ดน้ำต่อ", "ที่คว่ำจาน มีถาดรองน้ำ",
                "เรียงจานลงช่อง น้ำหยดลงถาด", "เคาน์เตอร์แห้ง ไม่ต้องเช็ดต่อ"]}), encoding="utf-8")
        return pack

    def test_flow_is_silent_and_meta_voice_is_last_line(self):
        from scripts import video_prompt
        with tempfile.TemporaryDirectory() as t:
            out = video_prompt.build_drive_prompts(self._pack(Path(t), words=True))
        voice = "ล้างจานเสร็จ ยังต้องเช็ดน้ำต่อ เคาน์เตอร์แห้ง ไม่ต้องเช็ดต่อ"
        self.assertEqual(out["meta/voice.txt"], voice + "\n")
        self.assertIn("a hand places a plate", out["flow/prompt.txt"])
        self.assertIn("no voice", out["flow/prompt.txt"])
        self.assertIn(voice, out["meta/prompt.txt"].splitlines()[-1])
        self.assertNotIn("end image", out["meta/prompt.txt"])

    def test_no_approved_words_means_no_voice(self):
        from scripts import video_prompt
        with tempfile.TemporaryDirectory() as t:
            out = video_prompt.build_drive_prompts(self._pack(Path(t), words=False))
        self.assertNotIn("meta/voice.txt", out)
        self.assertNotIn("Voice-over", out["meta/prompt.txt"])


if __name__ == "__main__":
    unittest.main()
