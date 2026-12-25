"""
Golden / snapshot tests: pin พฤติกรรมของ pack layout "legacy" (generated/ + 01-hero..04-context)
ก่อน refactor ให้ทุกไฟล์เรียก scripts/pack_layout.py (P0 ใน docs/plans/before-after-flow.md)
test พวกนี้ต้องผ่านทั้งก่อนและหลัง refactor โดยไม่แก้ expected value
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import (
    drive_sync,
    fb_post,
    flow_prep,
    gen_images,
    pre_qa,
    prepare_assets,
    qa_assemble,
    review_sheet,
    room_check,
    video_flow,
    video_prompt,
)
from scripts.overlay import overlay_package

LEGACY = ("01-hero.png", "02-close-up.png", "03-wide-angle.png", "04-context.png")
COLORS = [(200, 30, 30), (30, 200, 30), (30, 30, 200), (200, 200, 30)]


def make_legacy_pack(root: Path, name="2026-12-20_1200-golden", *, with_annotated=False) -> Path:
    pack = root / name
    (pack / "generated").mkdir(parents=True)
    for n, c in zip(LEGACY, COLORS):
        Image.new("RGB", (64, 64), c).save(pack / "generated" / n)
    (pack / "product.json").write_text(json.dumps({"target_post_date": "2026-12-20"}), encoding="utf-8")
    if with_annotated:
        (pack / "annotated").mkdir()
        for n, c in zip(LEGACY, COLORS):
            Image.new("RGB", (64, 64), c).save(pack / "annotated" / n)
    return pack


class LegacyNameConstantsTest(unittest.TestCase):
    def test_every_module_keeps_legacy_names_and_order(self):
        for mod in (prepare_assets, qa_assemble, pre_qa, room_check):
            self.assertEqual(tuple(mod.IMAGE_NAMES), LEGACY, mod.__name__)
        self.assertEqual(tuple(gen_images.CANONICAL_NAMES), LEGACY)
        self.assertEqual([f"{b[0]}.png" for b in video_flow.BEATS], list(LEGACY))
        self.assertEqual(video_flow.BEATS, video_prompt.BEATS)


class LegacyDriveSyncTest(unittest.TestCase):
    def test_dry_run_argv_list(self):
        calls = []

        def runner(argv, **k):
            calls.append(argv)
            return SimpleNamespace(returncode=0, stderr="")
        with tempfile.TemporaryDirectory() as t:
            pack = make_legacy_pack(Path(t))
            r = drive_sync.sync_pack(pack, runner=runner, base="gd:f", dry_run=True)
            first4 = calls[:4]
        self.assertTrue(r["ok"])
        self.assertEqual(r["uploaded"][:4], list(LEGACY))
        self.assertEqual([c[0:2] for c in first4], [["rclone", "copyto"]] * 4)
        self.assertEqual([c[2].replace(str(pack), "<P>") for c in first4], [f"<P>/generated/{n}" for n in LEGACY])
        self.assertEqual([c[3] for c in first4], [f"gd:f/1-todo/2026-12-20_1200-golden/{n}" for n in LEGACY])
        self.assertTrue(all(c[-1] == "--dry-run" for c in calls))

    def test_missing_image_error_message(self):
        with tempfile.TemporaryDirectory() as t:
            pack = make_legacy_pack(Path(t))
            (pack / "generated" / LEGACY[2]).unlink()
            r = drive_sync.sync_pack(pack, runner=lambda *a, **k: SimpleNamespace(returncode=0, stderr=""), base="gd:f")
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], f"missing: {LEGACY[2]}")


class LegacyFbPostOrderTest(unittest.TestCase):
    def test_order_from_post_json_image_paths(self):
        with tempfile.TemporaryDirectory() as t:
            pack = make_legacy_pack(Path(t), with_annotated=True)
            order = [f"annotated/{n}" for n in (LEGACY[3], LEGACY[0], LEGACY[1], LEGACY[2])]
            (pack / "post.json").write_text(json.dumps({"image_paths": order}), encoding="utf-8")
            got = [p.relative_to(pack).as_posix() for p in fb_post._image_order(pack)]
        self.assertEqual(got, order)

    def test_fallback_glob_annotated_sorted(self):
        with tempfile.TemporaryDirectory() as t:
            pack = make_legacy_pack(Path(t), with_annotated=True)
            got = [p.relative_to(pack).as_posix() for p in fb_post._image_order(pack)]
        self.assertEqual(got, [f"annotated/{n}" for n in LEGACY])


class LegacyReviewSheetTest(unittest.TestCase):
    def test_sheet_size_and_tile_order(self):
        with tempfile.TemporaryDirectory() as t:
            pack = make_legacy_pack(Path(t))
            out = review_sheet.build_sheet([pack], Path(t) / "sheet.png")
            img = Image.open(out).convert("RGB")
            tile, pad, label = review_sheet.TILE, review_sheet.PAD, review_sheet.LABEL
            self.assertEqual(img.size, (4 * (tile + pad) + pad, tile + label + 2 * pad))
            for c, color in enumerate(COLORS):
                x = pad + c * (tile + pad) + 10
                self.assertEqual(img.getpixel((x, pad + label + 10)), color)

    def test_pack_without_all_images_is_skipped(self):
        with tempfile.TemporaryDirectory() as t:
            pack = make_legacy_pack(Path(t))
            (pack / "generated" / LEGACY[0]).unlink()
            with self.assertRaises(ValueError):
                review_sheet.build_sheet([pack], Path(t) / "sheet.png")


class LegacyFlowPrepTest(unittest.TestCase):
    def test_prep_copies_four_images_and_prompt(self):
        with tempfile.TemporaryDirectory() as t:
            pack = make_legacy_pack(Path(t))
            dest = flow_prep.prep(pack, Path(t) / "out")
            names = sorted(p.name for p in dest.iterdir())
            self.assertEqual(names, sorted(list(LEGACY) + ["prompt.txt"]))

    def test_prep_returns_none_when_incomplete(self):
        with tempfile.TemporaryDirectory() as t:
            pack = make_legacy_pack(Path(t))
            (pack / "generated" / LEGACY[1]).unlink()
            self.assertIsNone(flow_prep.prep(pack, Path(t) / "out"))


class LegacyPreQaRoomCheckTest(unittest.TestCase):
    def test_pre_qa_missing_images(self):
        with tempfile.TemporaryDirectory() as t:
            pack = make_legacy_pack(Path(t))
            (pack / "generated" / LEGACY[3]).unlink()
            res = pre_qa.check_package(pack)
        self.assertFalse(res["ok"])
        self.assertEqual(res["regen"], [LEGACY[3]])
        self.assertEqual(res["error"], f"ไม่ครบ 4 รูป: ['{LEGACY[3]}']")

    def test_room_check_missing_images(self):
        with tempfile.TemporaryDirectory() as t:
            pack = make_legacy_pack(Path(t))
            (pack / "generated" / LEGACY[0]).unlink()
            res = room_check.check_package(pack, Path(t))
        self.assertEqual(res, {"ok": False, "error": f"ไม่ครบ 4 รูป: ['{LEGACY[0]}']", "flags": []})


class LegacyPrepareAssetsTest(unittest.TestCase):
    def test_post_json_image_paths(self):
        # prepare_assets เขียน image_paths = annotated/<legacy names>; pin ผ่านค่าคงที่ที่ใช้สร้าง
        self.assertEqual([f"annotated/{n}" for n in prepare_assets.IMAGE_NAMES],
                         [f"annotated/{n}" for n in LEGACY])


class LegacyOverlayTest(unittest.TestCase):
    def test_reads_generated_writes_annotated(self):
        with tempfile.TemporaryDirectory() as t:
            pack = make_legacy_pack(Path(t))
            overlay_package(pack, {LEGACY[0]: [{"text": "x", "x": 0.5, "y": 0.5}]})
            self.assertTrue((pack / "annotated").is_dir())
            self.assertEqual(sorted(p.name for p in (pack / "annotated").iterdir() if p.is_file()), [LEGACY[0]])


class LegacyGenImagesPathsTest(unittest.TestCase):
    def test_output_paths_under_generated(self):
        from offer_fixture import ok_words, valid_product
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "pack"
            out.mkdir()
            body = "".join(f"### {n}\n\n```text\nprompt for {n}\n```\n\n" for n in LEGACY)
            (out / "image-generation.md").write_text("# Brief\n\n## Final prompts\n\n" + body, encoding="utf-8")
            (out / "product.json").write_text(json.dumps(valid_product("111")), encoding="utf-8")
            ok_words(out)
            handoff = {"products": [{"item_id": "111", "name": "n", "category": "c", "shop_name": "s",
                                     "affiliate_link": "l", "reference_images": [], "output_dir": str(out)}]}
            prompts = gen_images.build_all_prompts(handoff)
            got = [Path(p["output_path"]).relative_to(out).as_posix() for p in prompts]
        self.assertEqual(got, [f"generated/{n}" for n in LEGACY])


if __name__ == "__main__":
    unittest.main()
