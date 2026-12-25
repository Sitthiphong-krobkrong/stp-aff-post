"""
Unit tests for T07 — Image generation resume in gen_images.py
ตรวจ build_all_prompts resume logic
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from unittest.mock import MagicMock, patch

from offer_fixture import ok_words, valid_product

from scripts import gen_images
from scripts.gen_images import ALBUM_SIZE, CANONICAL_NAMES, build_all_prompts


def _write_brief(output_dir: str, item_id: str = "111222333") -> None:
    """เขียน image-generation.md แบบ render แล้ว (prompt ละ 1 บรรทัด)"""
    body = "".join(f"### {n}\n\n```text\nprompt for {n}\n```\n\n" for n in CANONICAL_NAMES)
    Path(output_dir, "image-generation.md").write_text("# Brief\n\n## Final prompts\n\n" + body, encoding="utf-8")
    ok_words(output_dir)
    if not Path(output_dir, "product.json").exists():  # gen ต้องมีหลักฐาน offer ครบก่อน
        Path(output_dir, "product.json").write_text(json.dumps(valid_product(item_id)), encoding="utf-8")

_HANDOFF = {
    "products": [
        {
            "item_id": "111222333",
            "name": "กระทะเทฟลอน",
            "category": "เครื่องครัว",
            "shop_name": "shop-a",
            "affiliate_link": "https://shp.ee/abc",
            "reference_images": ["original/ref-0.jpg"],
            "output_dir": "",  # จะ override ด้วย tmp path ใน test
        }
    ]
}


def _make_handoff(output_dir: str) -> dict:
    handoff = json.loads(json.dumps(_HANDOFF))
    handoff["products"][0]["output_dir"] = output_dir
    _write_brief(output_dir)
    return handoff


class BuildAllPromptsNoResumeTests(unittest.TestCase):
    """build_all_prompts ไม่มี --resume → สร้างทุกรูปเสมอ"""

    def test_returns_all_images_for_one_product(self):
        """ผลิตภัณฑ์ 1 ชิ้น → 4 prompts"""
        with tempfile.TemporaryDirectory() as d:
            handoff = _make_handoff(d)
            prompts = build_all_prompts(handoff)
        self.assertEqual(len(prompts), ALBUM_SIZE)

    def test_image_index_sequence(self):
        """image_index เรียง 1-4 ตามลำดับ"""
        with tempfile.TemporaryDirectory() as d:
            handoff = _make_handoff(d)
            prompts = build_all_prompts(handoff)
        indices = [p["image_index"] for p in prompts]
        self.assertEqual(indices, list(range(1, ALBUM_SIZE + 1)))

    def test_output_path_uses_canonical_names(self):
        """output_path ของแต่ละ prompt ต้องใช้ canonical filename"""
        with tempfile.TemporaryDirectory() as d:
            handoff = _make_handoff(d)
            prompts = build_all_prompts(handoff)
        for idx, p in enumerate(prompts):
            self.assertTrue(
                p["output_path"].endswith(CANONICAL_NAMES[idx]),
                f"output_path {p['output_path']!r} ต้องลงท้ายด้วย {CANONICAL_NAMES[idx]}",
            )

    def test_no_resume_regenerates_existing_images(self):
        """ไม่มี --resume → ไม่ข้ามรูปที่มีอยู่แล้ว ยังคืน 4 prompts"""
        with tempfile.TemporaryDirectory() as d:
            handoff = _make_handoff(d)
            # สร้างไฟล์จำลองก่อน
            gen_dir = Path(d) / "generated"
            gen_dir.mkdir(parents=True)
            (gen_dir / CANONICAL_NAMES[0]).write_bytes(b"fake")
            (gen_dir / CANONICAL_NAMES[1]).write_bytes(b"fake")

            prompts = build_all_prompts(handoff, resume=False)
        self.assertEqual(len(prompts), ALBUM_SIZE)


class BuildAllPromptsResumeTests(unittest.TestCase):
    """build_all_prompts resume=True → ข้ามรูปที่มีอยู่แล้ว"""

    def test_resume_skips_existing_images(self):
        """ถ้ารูปอยู่แล้ว 2 ไฟล์ resume ต้องคืนแค่ 2 prompts"""
        with tempfile.TemporaryDirectory() as d:
            handoff = _make_handoff(d)
            gen_dir = Path(d) / "generated"
            gen_dir.mkdir(parents=True)
            (gen_dir / CANONICAL_NAMES[0]).write_bytes(b"fake")
            (gen_dir / CANONICAL_NAMES[1]).write_bytes(b"fake")

            prompts = build_all_prompts(handoff, resume=True)
        self.assertEqual(len(prompts), 2)

    def test_resume_skips_all_when_complete(self):
        """ถ้ามีรูปครบทั้ง 4 แล้ว resume ต้องคืน list ว่าง"""
        with tempfile.TemporaryDirectory() as d:
            handoff = _make_handoff(d)
            gen_dir = Path(d) / "generated"
            gen_dir.mkdir(parents=True)
            for name in CANONICAL_NAMES:
                (gen_dir / name).write_bytes(b"fake")

            prompts = build_all_prompts(handoff, resume=True)
        self.assertEqual(len(prompts), 0)

    def test_resume_generates_missing_images(self):
        """ถ้ามีรูปบางส่วน resume ต้องคืน prompt เฉพาะที่ขาด"""
        with tempfile.TemporaryDirectory() as d:
            handoff = _make_handoff(d)
            gen_dir = Path(d) / "generated"
            gen_dir.mkdir(parents=True)
            # มี 01, 03 — ขาด 02, 04
            (gen_dir / CANONICAL_NAMES[0]).write_bytes(b"fake")
            (gen_dir / CANONICAL_NAMES[2]).write_bytes(b"fake")

            prompts = build_all_prompts(handoff, resume=True)
        missing_indices = [p["image_index"] for p in prompts]
        self.assertIn(2, missing_indices)
        self.assertIn(4, missing_indices)
        self.assertNotIn(1, missing_indices)
        self.assertNotIn(3, missing_indices)

    def test_resume_no_existing_files_generates_all(self):
        """resume=True แต่ไม่มีไฟล์ใดเลย → คืนทั้ง 4"""
        with tempfile.TemporaryDirectory() as d:
            handoff = _make_handoff(d)
            prompts = build_all_prompts(handoff, resume=True)
        self.assertEqual(len(prompts), ALBUM_SIZE)


class MultiProductTests(unittest.TestCase):
    """ตรวจว่า resume ทำงานถูกต้องเมื่อมีหลายสินค้า"""

    def test_multi_product_resume_counts_per_product(self):
        """สินค้า 2 ชิ้น มีรูปครบใน product1, ไม่มีใน product2 → 4 prompts จาก product2"""
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            handoff = {
                "products": [
                    {
                        "item_id": "111",
                        "name": "สินค้าA",
                        "category": "cat",
                        "shop_name": "shop",
                        "affiliate_link": "https://shp.ee/a",
                        "reference_images": [],
                        "output_dir": d1,
                    },
                    {
                        "item_id": "222",
                        "name": "สินค้าB",
                        "category": "cat",
                        "shop_name": "shop",
                        "affiliate_link": "https://shp.ee/b",
                        "reference_images": [],
                        "output_dir": d2,
                    },
                ]
            }
            _write_brief(d1)
            _write_brief(d2)
            # product1 ครบทั้ง 4
            gen1 = Path(d1) / "generated"
            gen1.mkdir()
            for name in CANONICAL_NAMES:
                (gen1 / name).write_bytes(b"fake")

            prompts = build_all_prompts(handoff, resume=True)

        # เฉพาะ product2 ที่ต้องสร้าง
        self.assertEqual(len(prompts), ALBUM_SIZE)
        self.assertTrue(all(p["item_id"] == "222" for p in prompts))


if __name__ == "__main__":
    unittest.main()


class BriefSourceTests(unittest.TestCase):
    def test_prompt_comes_from_brief_and_ref_512(self):
        with tempfile.TemporaryDirectory() as d:
            prompts = build_all_prompts(_make_handoff(d))
        self.assertTrue(prompts[1]["prompt"].startswith("prompt for 02-close-up.png MEANING:"))
        self.assertTrue(prompts[0]["reference_image"].endswith("original/ref-512.webp"))

    def test_missing_brief_is_error_not_default_prompt(self):
        with tempfile.TemporaryDirectory() as d:
            handoff = json.loads(json.dumps(_HANDOFF))
            handoff["products"][0]["output_dir"] = d
            Path(d, "product.json").write_text(json.dumps(valid_product()), encoding="utf-8")
            prompts = build_all_prompts(handoff)
        self.assertEqual(prompts, [{"item_id": "111222333", "output_dir": d, "error": "brief_missing"}])

    def test_timeout_retries_then_succeeds_and_logs(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            prompts = build_all_prompts(_make_handoff(d))[:1]
            target = Path(prompts[0]["output_path"])
            calls = []

            def runner(argv, **kw):
                calls.append(argv)
                if len(calls) == 1:
                    raise subprocess.TimeoutExpired(argv, kw["timeout"])
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"png")
                return MagicMock(returncode=0, stdout="", stderr="")

            with patch("sys.stderr") as err:
                results = gen_images.run_codex(prompts, runner=runner, timeout=1, retries=2)
        self.assertEqual(len(calls), 2)
        self.assertTrue(results[0]["exists"])
        self.assertEqual(results[0]["attempts"], 2)
        logged = "".join(str(c.args[0]) for c in err.write.call_args_list)
        self.assertIn("TIMEOUT", logged)
        self.assertIn("RETRY", logged)

    def test_gives_up_after_retries(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            prompts = build_all_prompts(_make_handoff(d))[:1]
            runner = MagicMock(side_effect=subprocess.TimeoutExpired("x", 1))
            results = gen_images.run_codex(prompts, runner=runner, timeout=1, retries=2)
        self.assertEqual(runner.call_count, 2)  # ค้างครบ MAX_HANGS (2) = หยุด ไม่ retry ครั้งที่ 3
        self.assertFalse(results[0]["exists"])
        self.assertEqual(results[0]["codex_exit"], "aborted_hangs")

    def test_codex_command_and_run(self):
        with tempfile.TemporaryDirectory() as d:
            prompts = build_all_prompts(_make_handoff(d))
            argv = gen_images.codex_command(Path(d), prompts)
            self.assertEqual(argv[:2], ["codex", "exec"])
            self.assertIn(str(Path(d) / "original/ref-512.webp"), argv)
            self.assertIn("prompt for 04-context.png", argv[-1])
            runner = MagicMock(return_value=MagicMock(returncode=0))
            results = gen_images.run_codex(prompts + [{"item_id": "x", "error": "brief_missing"}], runner=runner, retries=0)
        self.assertEqual(runner.call_count, ALBUM_SIZE)
        self.assertEqual(len(results), ALBUM_SIZE)
        self.assertFalse(any(r["exists"] for r in results))


class FailureReasonTest(unittest.TestCase):
    """call ต้องบอก codex ว่า gen ทันที + pack path; ล้มต้อง log เหตุผลจริง (ไม่มี token/link); เหตุผลเดิมซ้ำ 2 ครั้งหยุด"""

    def _prompts(self, d, n=1):
        return build_all_prompts(_make_handoff(d))[:n]

    def test_command_says_generate_now_and_gives_pack_path(self):
        with tempfile.TemporaryDirectory() as d:
            item = self._prompts(d)[0]
            argv = gen_images.codex_command(Path(d), [item])
            text = argv[-1]
            self.assertIn("generate immediately", text)
            self.assertIn("Do NOT read AGENTS.md", text)
            self.assertIn("COPY the file image_gen produced to OUTPUT", text)
            self.assertIn("never pass image data or base64", text)
            self.assertIn(f"Pack folder: {d}", text)
            self.assertIn(f"OUTPUT: {item['output_path']}", text)
            self.assertIn("PROMPT:\nprompt for 01-hero.png", text)

    def test_single_item_call_uses_its_own_last_message_file(self):
        with tempfile.TemporaryDirectory() as d:
            prompts = self._prompts(d, 2)
            a = gen_images.codex_command(Path(d), [prompts[0]])
            b = gen_images.codex_command(Path(d), [prompts[1]])
            fa, fb = a[a.index("-o") + 1], b[b.index("-o") + 1]
            self.assertNotEqual(fa, fb)
            self.assertTrue(fa.endswith("codex-last-01-hero.txt"))
            both = gen_images.codex_command(Path(d), prompts)
            self.assertTrue(both[both.index("-o") + 1].endswith("codex-last-message.txt"))

    def test_redact_strips_links_and_tokens(self):
        t = gen_images.redact("see https://shp.ee/abc?x=1 key sk-abcdef1234567890 Bearer abc.def " + "A" * 40)
        self.assertNotIn("shp.ee", t)
        self.assertNotIn("sk-abcdef", t)
        self.assertNotIn("abc.def", t)
        self.assertNotIn("A" * 40, t)

    def test_failure_logs_last_message_and_stderr_without_secrets(self):
        with tempfile.TemporaryDirectory() as d:
            item = self._prompts(d)[0]
            last = gen_images.gen_dir(Path(d)) / "codex-last-01-hero.txt"

            def runner(argv, **kw):
                last.parent.mkdir(parents=True, exist_ok=True)
                last.write_text("FAIL: quota exceeded see https://x.example/y", encoding="utf-8")
                return MagicMock(returncode=1, stdout="", stderr="boom token sk-abcdef1234567890")

            with patch("sys.stderr") as err:
                res = gen_images.run_codex([item], runner=runner, retries=0)
            logged = "".join(str(c.args[0]) for c in err.write.call_args_list)
        self.assertIn("quota exceeded", logged)
        self.assertIn("boom token", logged)
        self.assertNotIn("x.example", logged)
        self.assertNotIn("sk-abcdef", logged)
        self.assertIn("quota exceeded", res[0]["reason"])
        self.assertNotIn("x.example", res[0]["reason"])

    def test_timeout_logs_partial_output(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            item = self._prompts(d)[0]
            runner = MagicMock(side_effect=subprocess.TimeoutExpired("x", 1, output=b"", stderr=b"stuck waiting on image_gen"))
            with patch("sys.stderr") as err:
                gen_images.run_codex([item], runner=runner, timeout=1, retries=0)
            logged = "".join(str(c.args[0]) for c in err.write.call_args_list)
        self.assertIn("stuck waiting on image_gen", logged)

    def test_same_refusal_twice_stops_without_more_calls(self):
        with tempfile.TemporaryDirectory() as d:
            items = self._prompts(d, 4)
            calls = []

            def runner(argv, **kw):
                calls.append(argv)
                out = next(i for i in items if i["output_path"] in argv[-1])
                last = gen_images.gen_dir(Path(d)) / f"codex-last-{Path(out['output_path']).stem}.txt"
                last.parent.mkdir(parents=True, exist_ok=True)
                last.write_text(f"FAIL: image-generation.md not found ({Path(out['output_path']).name})", encoding="utf-8")
                return MagicMock(returncode=0, stdout="", stderr="")

            res = gen_images.run_codex(items, runner=runner, retries=2, parallel=1)
        self.assertEqual(len(calls), 2)  # ครั้งที่ 2 ของเหตุผลเดิม = หยุด ที่เหลือไม่เรียก
        self.assertTrue(all(not r["exists"] for r in res))
        self.assertEqual({r["codex_exit"] for r in res}, {"aborted_refusal"})

    def test_different_reasons_do_not_trip(self):
        with tempfile.TemporaryDirectory() as d:
            items = self._prompts(d, 2)
            n = {"i": 0}

            def runner(argv, **kw):
                n["i"] += 1
                last = gen_images.gen_dir(Path(d)) / ("codex-last-01-hero.txt" if "01-hero" in argv[-1] else "codex-last-02-close-up.txt")
                last.parent.mkdir(parents=True, exist_ok=True)
                last.write_text(f"FAIL: reason number {'a' * n['i']}", encoding="utf-8")
                return MagicMock(returncode=0, stdout="", stderr="")

            res = gen_images.run_codex(items, runner=runner, retries=0, parallel=1)
        self.assertEqual(n["i"], 2)
        self.assertNotIn("aborted_refusal", {r["codex_exit"] for r in res})

    def test_refusal_key_ignores_paths_and_numbers(self):
        a = gen_images.refusal_key("FAIL: /a/b/1-x.png: image-generation.md not found 3")
        b = gen_images.refusal_key("FAIL: /c/d/2-y.png: image-generation.md not found 9")
        self.assertEqual(a, b)


class AlertFailuresTest(unittest.TestCase):
    def test_alerts_only_when_attempts_exhausted(self):
        sent = []
        results = [
            {"output_path": "/x/pack-a/generated/01-hero.png", "exists": False, "attempts": 3},
            {"output_path": "/x/pack-a/generated/02-close-up.png", "exists": True, "attempts": 3},
            {"output_path": "/x/pack-b/generated/01-hero.png", "exists": False, "attempts": 1},
        ]
        names = gen_images.alert_failures(results, retries=2, notify_fn=lambda *a, **k: sent.append(a))
        self.assertEqual(names, ["pack-a/01-hero.png"])
        self.assertEqual(len(sent), 1)

    def test_no_alert_when_all_ok(self):
        sent = []
        gen_images.alert_failures([{"output_path": "/x/p/generated/a.png", "exists": True, "attempts": 1}],
                                  retries=2, notify_fn=lambda *a, **k: sent.append(a))
        self.assertEqual(sent, [])


class CalloutMeaningTests(unittest.TestCase):
    """คำที่ STP OK ของรูปไหน เข้า prompt ของรูปนั้นเป็นความหมาย พร้อมห้ามเขียนตัวหนังสือ"""

    def test_each_prompt_gets_its_own_line(self):
        with tempfile.TemporaryDirectory() as d:
            prompts = build_all_prompts(_make_handoff(d))
        lines = ["หนึ่ง สอง", "สาม สี่", "ห้า หก", "เจ็ด แปด"]
        for p, line in zip(prompts, lines):
            self.assertIn(f'"{line}"', p["prompt"])
            self.assertIn("Do NOT write, draw or render", p["prompt"])
            self.assertEqual([x for x in lines if x in p["prompt"]], [line])

    def test_multiline_callout_is_joined(self):
        self.assertIn('"บน ล่าง"', gen_images._with_meaning("p", "บน\nล่าง"))
        self.assertEqual(gen_images._with_meaning("p", ""), "p")
