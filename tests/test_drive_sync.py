import json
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
    (pack / "product.json").write_text(json.dumps({"target_post_date": post_date}), encoding="utf-8")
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
        self.assertEqual([c[-1] for c in calls][:4], [f"gd:f/2026-12-20_1200-test/{n}" for n in IMAGE_NAMES])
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
        self.assertIn("prompt.txt", r["uploaded"])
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


if __name__ == "__main__":
    unittest.main()
