import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import callout_sets, overlay

NAMES = ("1-problem.png", "2-product.png", "3-in-use.png", "4-result.png")


def _pack(d: Path) -> Path:
    (d / "product.json").write_text(json.dumps({"layout": "ba-v1"}), encoding="utf-8")
    gen = d / "images"
    gen.mkdir()
    for i, n in enumerate(NAMES):
        img = Image.new("RGB", (640, 640), (120, 130, 140))
        dr = ImageDraw.Draw(img)
        dr.ellipse((60, 60, 160, 160), fill=(250, 250, 200))  # จุดสว่างใบ 1 (ซ้ายบน)
        if i:
            dr.rectangle((380, 300, 560, 520), fill=(30, 20, 10))  # สินค้า/มือ ขวาล่าง
        img.save(gen / n)
    return d


class CalloutSetsTests(unittest.TestCase):
    def test_targets_follow_changed_region_and_text_avoids_it(self):
        with tempfile.TemporaryDirectory() as t:
            pkg = _pack(Path(t))
            (tx, ty), avoid = callout_sets.plan_target(pkg / "images", NAMES, "2-product.png")
            self.assertTrue(0.55 < tx < 0.9 and 0.45 < ty < 0.85)
            self.assertEqual(len(avoid), 1)
            (bx, by), no_avoid = callout_sets.plan_target(pkg / "images", NAMES, "1-problem.png")
            self.assertTrue(bx < 0.4 and by < 0.4)
            self.assertEqual(no_avoid, [])
            img = Image.open(pkg / "images" / "2-product.png").convert("RGBA")
            font = overlay._find_arrow_font(36)
            box = [v * 640 for v in avoid[0]]
            cx, cy = overlay.auto_place_text(img, "ทดสอบ\nข้อความ", int(tx * 640), int(ty * 640), font, [tuple(box)])
            bw, bh = overlay._text_box_size("ทดสอบ\nข้อความ", font)
            hit = cx - bw / 2 < box[2] and cx + bw / 2 > box[0] and cy - bh / 2 < box[3] and cy + bh / 2 > box[1]
            self.assertFalse(hit)

    def test_three_sets_preview_and_apply(self):
        sets = {k: {n: {"text": f"{k}ภาพ{i}\nมู่ลี่ไม้ลาย"} for i, n in enumerate(NAMES)} for k in "ABC"}
        with tempfile.TemporaryDirectory() as t:
            pkg = _pack(Path(t))
            (pkg / callout_sets.OPTIONS).write_text(json.dumps(sets, ensure_ascii=False), encoding="utf-8")
            res = callout_sets.make_options_preview(pkg)
            self.assertEqual(set(res), {"A", "B", "C"})
            self.assertEqual(Image.open(pkg / callout_sets.PREVIEW).size, (320 * 4, 320 * 3))
            ap = callout_sets.apply_set(pkg, "B")
            post = json.loads((pkg / "post.json").read_text(encoding="utf-8"))
            self.assertEqual(set(post["image_callouts"]), set(NAMES))
            c = post["image_callouts"]["2-product.png"][0]
            self.assertTrue(all(k in c for k in ("x", "y", "tx", "ty")))
            self.assertNotIn("avoid", c)
            self.assertTrue((pkg / "annotated" / "2-product.png").exists())
        self.assertIn("ok", ap)

    def test_missing_set_reported(self):
        with tempfile.TemporaryDirectory() as t:
            pkg = _pack(Path(t))
            (pkg / callout_sets.OPTIONS).write_text(json.dumps({"A": {}}), encoding="utf-8")
            self.assertFalse(callout_sets.apply_set(pkg, "Z")["ok"])
