import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import drive_sync, review_sheet, video_flow
from scripts import pack_layout as pl
from scripts.brief import BA_BRIEF_TEMPLATE, BRIEF_TEMPLATE, render_markdown

BA = ("1-problem.png", "2-product.png", "3-in-use.png", "4-result.png")
LEGACY = ("01-hero.png", "02-close-up.png", "03-wide-angle.png", "04-context.png")


def pack_with(root: Path, **files) -> Path:
    pack = root / "p"
    pack.mkdir()
    for name, data in files.items():
        (pack / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    return pack


class LayoutOfTest(unittest.TestCase):
    def test_default_legacy_without_files(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(pl.layout_of(pack_with(Path(t))), "legacy")

    def test_legacy_when_field_missing(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(pl.layout_of(pack_with(Path(t), product={"a": 1})), "legacy")

    def test_corrupt_json_is_legacy(self):
        with tempfile.TemporaryDirectory() as t:
            pack = pack_with(Path(t))
            (pack / "product.json").write_text("{not json", encoding="utf-8")
            self.assertEqual(pl.layout_of(pack), "legacy")

    def test_product_json_wins_over_post_json(self):
        with tempfile.TemporaryDirectory() as t:
            pack = pack_with(Path(t), product={"layout": "ba-v1"}, post={"layout": "legacy"})
            self.assertEqual(pl.layout_of(pack), "ba-v1")

    def test_post_json_used_when_product_has_none(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(pl.layout_of(pack_with(Path(t), product={}, post={"layout": "ba-v1"})), "ba-v1")

    def test_unknown_layout_raises(self):
        with tempfile.TemporaryDirectory() as t, self.assertRaises(ValueError):
            pl.layout_of(pack_with(Path(t), product={"layout": "v9"}))


class ResolverTest(unittest.TestCase):
    def test_legacy_values(self):
        with tempfile.TemporaryDirectory() as t:
            pack = pack_with(Path(t))
            self.assertEqual(pl.image_names(pack), LEGACY)
            self.assertEqual(pl.gen_dir(pack), pack / "generated")
            self.assertEqual(pl.roles(pack), ("hero", "close_up", "wide_angle", "context"))

    def test_ba_v1_values(self):
        with tempfile.TemporaryDirectory() as t:
            pack = pack_with(Path(t), product={"layout": "ba-v1"})
            self.assertEqual(pl.image_names(pack), BA)
            self.assertEqual(pl.gen_dir(pack), pack / "images")
            self.assertEqual(pl.roles(pack), ("problem", "product", "in_use", "result"))
            self.assertEqual(pl.image_stems(pack), ("1-problem", "2-product", "3-in-use", "4-result"))

    def test_gen_dirname(self):
        self.assertEqual(pl.gen_dirname(None), "generated")
        self.assertEqual(pl.gen_dirname("ba-v1"), "images")
        with self.assertRaises(ValueError):
            pl.gen_dirname("x")


class BaV1ConsumersTest(unittest.TestCase):
    def _ba_pack(self, root: Path) -> Path:
        pack = pack_with(root, product={"layout": "ba-v1", "target_post_date": "2026-12-18"})
        (pack / "images").mkdir()
        for n in BA:
            Image.new("RGB", (32, 32), (10, 20, 30)).save(pack / "images" / n)
        return pack

    def test_drive_sync_uploads_ba_names_from_images_dir(self):
        calls = []

        def runner(argv, **k):
            calls.append(argv)
            from types import SimpleNamespace
            return SimpleNamespace(returncode=0, stderr="")
        with tempfile.TemporaryDirectory() as t:
            pack = self._ba_pack(Path(t))
            r = drive_sync.sync_pack(pack, runner=runner, base="gd:f")
            self.assertTrue(r["ok"])
            # layout Drive ของ ba-v1 (23 ธ.ค.): ชุด flow/ + meta/ + extra/ ; ไม่ส่ง annotated/
            self.assertEqual(r["uploaded"][:5], ["flow/1-start.png", "flow/2-end.png", "meta/1-start.png",
                                                 "extra/2-product.png", "extra/3-in-use.png"])
            self.assertTrue(all("/images/" in c[2] for c in calls[:5]))
            self.assertIn("PHONE.txt", r["uploaded"])
            self.assertFalse(any("annotated" in c[2] for c in calls))

    def test_review_sheet_reads_images_dir(self):
        with tempfile.TemporaryDirectory() as t:
            pack = self._ba_pack(Path(t))
            out = review_sheet.build_sheet([pack], Path(t) / "s.png")
            self.assertTrue(out.is_file())

    def test_video_beats_use_ba_stems_and_keep_labels(self):
        with tempfile.TemporaryDirectory() as t:
            pack = self._ba_pack(Path(t))
            b = video_flow.beats(pack)
            self.assertEqual([x[0] for x in b], [n[:-4] for n in BA])
            self.assertEqual([x[1] for x in b], ["problem", "product", "in_use", "result"])
            self.assertEqual([x[2:] for x in b], [x[2:] for x in video_flow.BEATS])

    def test_video_beats_legacy_is_same_object(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertIs(video_flow.beats(pack_with(Path(t))), video_flow.BEATS)


class BriefProvenanceTest(unittest.TestCase):
    BRIEF: ClassVar[dict] = {**BRIEF_TEMPLATE, "product": "a pan", "scene": "on a counter", "grounding": "wooden counter",
             "shots": {"hero": "h", "close_up": "c", "wide_angle": "w", "context": "hand holds it"}}

    def test_legacy_provenance_uses_generated(self):
        md = render_markdown(dict(self.BRIEF), {"product_type": "x"}, today="2026-12-16")
        self.assertIn("| generated/01-hero.png |", md)

    def test_ba_layout_provenance_uses_images(self):
        brief = {**BA_BRIEF_TEMPLATE, "product": "a pan", "scene": "on a counter", "grounding": "wooden counter",
                 "shots": {"problem": "p", "product": "m", "in_use": "hand holds it", "result": "r"},
                 "changes": {"problem": "add mess", "result": "clean"}}
        md = render_markdown(brief, {"product_type": "x", "layout": "ba-v1"}, today="2026-12-16")
        self.assertIn("| images/2-product.png |", md)
        self.assertIn("| images/1-problem.png |", md)


if __name__ == "__main__":
    unittest.main()
