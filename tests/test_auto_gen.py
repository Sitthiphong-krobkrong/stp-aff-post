import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import auto_gen, weekly_links


class StageTest(unittest.TestCase):
    def test_stage_write_skips_ai_when_ready(self):
        calls = []
        with patch.object(auto_gen, "_checks", return_value={"caption": True, "brief": True}):
            held = auto_gen.stage_write([Path("a")], ai=lambda *a, **k: calls.append(a))
        self.assertEqual((held, calls), ([], []))

    def test_stage_write_one_session_for_whole_batch(self):
        calls = []
        with patch.object(auto_gen, "_checks", return_value={"caption": False, "brief": False}):
            held = auto_gen.stage_write([Path("a"), Path("b")], ai=lambda p, label, **k: calls.append((p, label)))
        self.assertEqual(len(calls), 1)
        self.assertIn("- a", calls[0][0]); self.assertIn("- b", calls[0][0])
        self.assertEqual(len(held), 2)  # ai ไม่ได้เขียนจริง = ยังค้าง

    def test_pre_qa_regen_once_then_hold(self):
        from scripts import pre_qa
        regen_calls = []
        with tempfile.TemporaryDirectory() as t, \
                patch.object(pre_qa, "check_package", return_value={"ok": False, "flags": [], "regen": []}):
            ok, bad = auto_gen.stage_pre_qa([Path(t)], regen=lambda ps: regen_calls.append(ps))
        self.assertEqual((ok, len(bad), len(regen_calls)), ([], 1, 1))

    def test_run_notifies_review_sheet_and_held(self):
        sent = []
        with tempfile.TemporaryDirectory() as t:
            pack = Path(t) / "pack"
            for d in ("generated", "annotated"):
                (pack / d).mkdir(parents=True)
            names = ("01-hero.png", "02-close-up.png", "03-wide-angle.png", "04-context.png")
            from PIL import Image
            for n in names:
                Image.new("RGB", (64, 64), (1, 2, 3)).save(pack / "generated" / n)
                Image.new("RGB", (64, 64), (1, 2, 3)).save(pack / "annotated" / n)
            h = Path(t) / "handoff-2030-01-01.json"
            h.write_text(json.dumps({"products": [{"output_dir": str(pack)}]}), encoding="utf-8")
            with patch.object(auto_gen, "ROOT", Path(t)), patch.object(auto_gen, "LOG", Path(t) / "log.jsonl"), \
                    patch.object(auto_gen, "stage_gen", return_value=[]), \
                    patch.object(auto_gen, "stage_write", return_value=[]), \
                    patch.object(auto_gen, "_checks", return_value={"images": True}), \
                    patch.object(auto_gen, "stage_pre_qa", return_value=([pack], [])), \
                    patch.object(auto_gen, "stage_qa", return_value=[pack]):
                drive_calls = []
                res = auto_gen.run([h], notify_fn=lambda *a, **k: sent.append(a),
                                   drive_fn=lambda ps, **k: drive_calls.append(ps))
        self.assertEqual(drive_calls, [[pack]])
        self.assertEqual(res["reviewed"], 1)
        self.assertEqual(len(sent), 1)
        self.assertIn("approve", sent[0][0])

    def test_drive_failure_never_blocks_run(self):
        sent = []
        with tempfile.TemporaryDirectory() as t, patch.object(auto_gen, "LOG", Path(t) / "log.jsonl"):
            def boom(*a, **k):
                raise RuntimeError("rclone exploded")
            auto_gen._drive_upload([Path(t)], lambda *a, **k: sent.append(a), boom)
        self.assertEqual(sent, [])

    def test_run_never_raises(self):
        sent = []
        with tempfile.TemporaryDirectory() as t, patch.object(auto_gen, "LOG", Path(t) / "log.jsonl"):
            res = auto_gen.run([Path(t) / "missing.json"], notify_fn=lambda *a, **k: sent.append(a))
        self.assertIn("error", res)
        self.assertEqual(len(sent), 1)


class WeeklyLinksTest(unittest.TestCase):
    def test_build_parses_path(self):
        r = SimpleNamespace(returncode=0, stdout="pbcopy < output/.handoff/links-snippet-week-2030-01-01.js\n", stderr="")
        self.assertEqual(weekly_links.build(7, runner=lambda *a, **k: r), "output/.handoff/links-snippet-week-2030-01-01.js")

    def test_build_none_when_nothing(self):
        r = SimpleNamespace(returncode=0, stdout="", stderr="ไม่มี pack")
        self.assertIsNone(weekly_links.build(7, runner=lambda *a, **k: r))

    def test_build_raises_on_failure(self):
        r = SimpleNamespace(returncode=1, stdout="", stderr="boom")
        with self.assertRaises(RuntimeError):
            weekly_links.build(7, runner=lambda *a, **k: r)


if __name__ == "__main__":
    unittest.main()
