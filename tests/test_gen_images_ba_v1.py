"""gen_images layout ba-v1: 2 wave, edit แนบรูปฐาน, timeout แยกตามชนิด, wave 2 ไม่เริ่มถ้าไม่มีรูปฐาน"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from offer_fixture import valid_product
from scripts import gen_images

NAMES = ("1-problem.png", "2-product.png", "3-in-use.png", "4-result.png")


def _pack(d: str, edit_base: str = "in_use") -> dict:
    product = {**valid_product("111222333"), "layout": "ba-v1"}
    Path(d, "product.json").write_text(json.dumps(product), encoding="utf-8")
    Path(d, "brief.json").write_text(json.dumps({"layout": "ba-v1", "edit_base": edit_base}), encoding="utf-8")
    body = "".join(f"### {n}\n\n```text\nprompt for {n}\n```\n\n" for n in NAMES)
    Path(d, "image-generation.md").write_text("# Brief\n\n" + body, encoding="utf-8")
    return {"products": [{"item_id": "111222333", "name": "x", "output_dir": d}]}


class BaV1GenTests(unittest.TestCase):
    def test_prompts_tagged_with_wave_and_base(self):
        with tempfile.TemporaryDirectory() as d:
            prompts = gen_images.build_all_prompts(_pack(d))
            by = {Path(p["output_path"]).name: p for p in prompts}
        self.assertEqual([p["output_path"].split("/")[-2] for p in prompts], ["images"] * 4)
        self.assertEqual((by["2-product.png"]["wave"], by["3-in-use.png"]["wave"]), (1, 1))
        self.assertEqual((by["1-problem.png"]["wave"], by["4-result.png"]["wave"]), (2, 2))
        self.assertTrue(by["1-problem.png"]["base_image"].endswith("images/3-in-use.png"))
        self.assertNotIn("base_image", by["2-product.png"])

    def test_edit_base_product(self):
        with tempfile.TemporaryDirectory() as d:
            prompts = gen_images.build_all_prompts(_pack(d, "product"))
        by = {Path(p["output_path"]).name: p for p in prompts}
        self.assertTrue(by["4-result.png"]["base_image"].endswith("images/2-product.png"))

    def test_waves_run_in_order_with_base_attached_and_edit_timeout(self):
        calls = []
        with tempfile.TemporaryDirectory() as d:
            prompts = gen_images.build_all_prompts(_pack(d))

            def runner(argv, **kw):
                text = argv[-1]
                out = next(l.split("OUTPUT: ")[1] for l in text.splitlines() if l.startswith("OUTPUT: "))
                calls.append((Path(out).name, argv, kw["timeout"]))
                Path(out).write_bytes(b"png")
                return MagicMock(returncode=0, stdout="", stderr="")

            results = gen_images.run_codex(prompts, runner=runner, timeout=11, edit_timeout=99, parallel=1)
        self.assertEqual([c[0] for c in calls][:2], ["2-product.png", "3-in-use.png"])
        self.assertEqual({c[0] for c in calls[2:]}, {"1-problem.png", "4-result.png"})
        self.assertTrue(all(r["exists"] for r in results))
        gen_call = calls[0]
        self.assertIn("original/ref-512.webp", " ".join(gen_call[1]))
        self.assertEqual(gen_call[2], 11)
        edit = next(c for c in calls if c[0] == "1-problem.png")
        self.assertEqual(edit[2], 99)
        self.assertEqual(edit[1][edit[1].index("-i") + 1].split("/")[-1], "3-in-use.png")
        self.assertNotIn("ref-512", " ".join(edit[1][:-1]))
        self.assertTrue(any("codex-last-1-problem.txt" in a for a in edit[1]))

    def test_wave2_skipped_when_base_missing(self):
        with tempfile.TemporaryDirectory() as d:
            prompts = gen_images.build_all_prompts(_pack(d))
            runner = MagicMock(return_value=MagicMock(returncode=1, stdout="", stderr=""))
            results = gen_images.run_codex(prompts, runner=runner, timeout=1, retries=0, parallel=1)
        # wave 1 ถูกเรียก (2 ครั้ง ล้ม) wave 2 ไม่ถูกเรียก
        self.assertEqual(runner.call_count, 2)
        skipped = [r for r in results if r["codex_exit"] == "skipped_no_base"]
        self.assertEqual(len(skipped), 2)
        self.assertEqual(gen_images.alert_failures(results, retries=0, notify_fn=lambda *a, **k: None).__len__(), 2)


if __name__ == "__main__":
    unittest.main()
