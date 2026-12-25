import sys
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import pre_qa
from scripts.brief import build_prompt
from scripts.product_select import image_gen_risk_screen
from scripts.scrape import Product


def _scene(path: Path, seed: int, box=(240, 240, 400, 400), size=640):
    """พื้นหลัง gradient (ทิศ/สีต่างกันตาม seed) + สินค้ากลางภาพ"""
    img = Image.new("RGB", (size, size))
    px = img.load()
    for y in range(size):
        for x in range(size):
            t = (x if seed % 2 else y) / size if seed < 3 else ((x + y) / (2 * size))
            px[x, y] = (int(90 + 100 * t * seed % 160), int(150 - 60 * t), int(80 + 40 * seed + 60 * (1 - t)) % 255)
    d = ImageDraw.Draw(img)
    d.rectangle(box, fill=(30 + seed * 5, 40, 20))
    for k in range(seed):  # ต่างกันระหว่างใบ
        d.ellipse((20 + 60 * k, 20, 60 + 60 * k, 60), outline=(255, 255, 255), width=3)
    img.save(path)


class PreQaTest(unittest.TestCase):
    def _images(self, tmp, **over):
        out = {}
        for i, n in enumerate(pre_qa.IMAGE_NAMES):
            p = Path(tmp) / n
            _scene(p, i + 1, **over.get(n, {}))
            out[n] = p
        return out

    def test_good_set_passes(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(pre_qa.check_images(self._images(t)), [])

    def test_blank_image_flagged(self):
        with tempfile.TemporaryDirectory() as t:
            imgs = self._images(t)
            Image.new("RGB", (640, 640), (120, 120, 120)).save(imgs["03-wide-angle.png"])
            codes = {(f["image"], f["code"]) for f in pre_qa.check_images(imgs)}
            self.assertIn(("03-wide-angle.png", "blank"), codes)

    def test_too_small_flagged(self):
        with tempfile.TemporaryDirectory() as t:
            imgs = self._images(t)
            _scene(imgs["04-context.png"], 4, box=(50, 50, 100, 100), size=300)
            self.assertIn("too_small", {f["code"] for f in pre_qa.check_images(imgs)})

    def test_near_duplicate_flagged(self):
        with tempfile.TemporaryDirectory() as t:
            imgs = self._images(t)
            Image.open(imgs["01-hero.png"]).save(imgs["03-wide-angle.png"])
            self.assertIn("near_duplicate", {f["code"] for f in pre_qa.check_images(imgs)})

    def test_off_center_hero_flagged(self):
        with tempfile.TemporaryDirectory() as t:
            imgs = self._images(t)
            img = Image.new("RGB", (640, 640), (200, 200, 200))
            ImageDraw.Draw(img).rectangle((540, 540, 636, 636), fill=(10, 10, 10))
            img.save(imgs["01-hero.png"])
            flags = pre_qa.check_images(imgs)
            self.assertIn(("01-hero.png", "off_center"), {(f["image"], f["code"]) for f in flags})

    def test_missing_images_regen_all(self):
        with tempfile.TemporaryDirectory() as t:
            res = pre_qa.check_package(Path(t))
            self.assertFalse(res["ok"])
            self.assertEqual(len(res["regen"]), 4)


class BriefLockTest(unittest.TestCase):
    BRIEF: ClassVar[dict] = {"product": "p", "scene": "s", "grounding": "g", "shots": {k: "x" for k in ("hero", "close_up", "wide_angle", "context")}}

    def test_default_locks(self):
        hero = build_prompt(self.BRIEF, "hero")
        self.assertIn("centered in frame", hero)
        self.assertIn("exactly ONE unit", hero)
        self.assertIn("no brand logo", hero)
        self.assertNotIn("centered in frame", build_prompt(self.BRIEF, "context"))

    def test_multi_item_skips_single_unit_lock(self):
        self.assertNotIn("exactly ONE unit", build_prompt({**self.BRIEF, "multi_item": True}, "hero"))


class RiskScreenTest(unittest.TestCase):
    def _p(self, name):
        return Product(item_id="1", shop_id="2", name=name, category="", price_range="100", commission_rate=0.1,
                       image_urls=[], product_url="", sales_count=1) if False else type("P", (), {"name": name, "category": ""})()

    def test_multi_unit_red(self):
        self.assertEqual(image_gen_risk_screen(self._p("ที่หนีบ เซ็ต 12 ชิ้น"))[0], "red")
        self.assertEqual(image_gen_risk_screen(self._p("กล่องเก็บของ x6"))[0], "red")

    def test_dimensions_not_multi_unit(self):
        self.assertEqual(image_gen_risk_screen(self._p("พรมเช็ดเท้า 30x40 cm"))[0], "green")
        self.assertEqual(image_gen_risk_screen(self._p("แก้วน้ำ 1 ชิ้น"))[0], "green")


if __name__ == "__main__":
    unittest.main()


class MopFamilyTest(unittest.TestCase):
    def test_mop_spelling_variants_share_family(self):
        from scripts.product_type import infer_type_family as fam
        for name in ("SJEASYMOP ไม้ม๊อบพร้อมถังรีดน้ำ", "ไม้ถูพื้นม็อบผ้า1ผืน", "SJ ไม้ถูพืัน ถังปั่นม็อบ", "spin_mop"):
            self.assertEqual(fam(name), "mop", name)


class SceneLockTests(unittest.TestCase):
    def _img(self, path, shift=0, seed=1):
        import random

        from PIL import Image, ImageDraw
        rnd = random.Random(seed)
        im = Image.new("RGB", (256, 256), (200, 190, 180))
        d = ImageDraw.Draw(im)
        for _ in range(14):
            x, y = rnd.randint(0, 220), rnd.randint(0, 220)
            d.rectangle([x + shift, y, x + shift + 30, y + 30], fill=(rnd.randint(0, 255),) * 3)
        im.save(path)

    def test_same_camera_passes_and_different_scene_flags(self):
        import tempfile
        from pathlib import Path

        from scripts.pre_qa import check_scene_lock
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            self._img(t / "a.png")
            self._img(t / "b.png")
            self._img(t / "c.png", seed=9)
            ok = check_scene_lock({"1-problem.png": t / "a.png", "4-result.png": t / "b.png"})
            self.assertEqual(ok, ([], []))
            flags, warns = check_scene_lock({"1-problem.png": t / "a.png", "4-result.png": t / "c.png"})
            self.assertTrue(flags or warns)


class EditRegionTests(unittest.TestCase):
    def _base(self, path):
        img = Image.new("RGB", (640, 640), (120, 130, 140))
        ImageDraw.Draw(img).rectangle((200, 100, 440, 400), outline=(250, 250, 250), width=6)
        img.save(path)

    def _edit(self, path, box):
        self._base(path)
        img = Image.open(path)
        ImageDraw.Draw(img).rectangle(box, fill=(20, 20, 20))
        img.save(path)

    def test_change_inside_region_passes_and_outside_flags(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self._base(d / "1-problem.png")
            self._edit(d / "2-product.png", (210, 110, 430, 390))   # ในหน้าต่าง
            self._edit(d / "4-result.png", (20, 450, 200, 620))     # นอกกรอบ
            imgs = {n: d / n for n in ("1-problem.png", "2-product.png", "4-result.png")}
            flags, _ = pre_qa.check_edit_region(imgs, [[0.28, 0.12, 0.72, 0.68]])
        self.assertEqual([f["image"] for f in flags], ["4-result.png"])
        self.assertEqual(flags[0]["code"], "edit_outside_region")

    def test_no_region_warns_only_when_wide(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self._base(d / "1-problem.png")
            self._edit(d / "2-product.png", (0, 0, 600, 600))
            self._edit(d / "4-result.png", (210, 110, 430, 390))
            imgs = {n: d / n for n in ("1-problem.png", "2-product.png", "4-result.png")}
            flags, warns = pre_qa.check_edit_region(imgs, None)
        self.assertEqual(flags, [])
        self.assertEqual([w["image"] for w in warns], ["2-product.png"])

    def test_near_duplicate_skipped_for_edit_layout(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self._base(d / "a.png")
            self._base(d / "b.png")
            imgs = {"a.png": d / "a.png", "b.png": d / "b.png"}
            self.assertTrue(any(f["code"] == "near_duplicate" for f in pre_qa.check_images(imgs)))
            self.assertFalse(any(f["code"] == "near_duplicate" for f in pre_qa.check_images(imgs, skip_duplicate=True)))
