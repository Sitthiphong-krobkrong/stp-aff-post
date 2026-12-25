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


HOOK = "แดดบ่ายส่องโดนทีวีกับโซฟาทุกวัน"
SCORE = {k: True for k in "01234"}


def _options(hook=HOOK):
    out = {"recommended": "A", "recommended_reason": "ตรงปัญหาที่เห็น"}
    for k in "ABC":
        out[k] = {"hook": hook, "rule0": "แดดส่อง > มู่ลี่ปรับใบ > แดดหาย", "score": dict(SCORE),
                  **{n: {"text": f"{k}ภาพ{i}\nมู่ลี่ไม้ลาย"} for i, n in enumerate(NAMES)}}
    return out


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
        sets = _options()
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

    def _run(self, opts, brief_hook=None, caption=None):
        with tempfile.TemporaryDirectory() as t:
            pkg = _pack(Path(t))
            (pkg / callout_sets.OPTIONS).write_text(json.dumps(opts, ensure_ascii=False), encoding="utf-8")
            if brief_hook:
                (pkg / "brief.json").write_text(json.dumps({"hook": brief_hook}, ensure_ascii=False), encoding="utf-8")
            if caption:
                (pkg / "caption.txt").write_text(caption, encoding="utf-8")
            return callout_sets.make_options_preview(pkg), callout_sets.apply_set(pkg, "A")

    def test_hook_required_and_no_exact_price(self):
        opts = _options()
        del opts["A"]["hook"]
        res, _ap = self._run(opts)
        self.assertFalse(res["A"]["ok"])
        res, _ = self._run(_options("ไม่ถึง 300 บาท ได้ที่ใส่ผ้าครบมุม"))
        self.assertTrue(any("ราคา" in e for e in res["A"]["errors"]))
        res, _ = self._run(_options("หลักร้อย ได้ที่ใส่ผ้าครบมุมห้อง"))
        self.assertTrue(res["A"]["ok"])

    def test_rule0_and_checklist_enforced(self):
        opts = _options()
        opts["A"]["score"]["0"] = False
        opts["B"]["rule0"] = ""
        res, _ = self._run(opts)
        self.assertFalse(res["A"]["ok"])
        self.assertFalse(res["B"]["ok"])
        self.assertTrue(res["C"]["ok"])

    def test_recommended_hook_matches_brief_and_caption(self):
        res, ap = self._run(_options(), brief_hook="ผ้ารอซักกองข้างเตียงทุกเย็น")
        self.assertFalse(res["A"]["ok"])
        res, ap = self._run(_options(), brief_hook=HOOK, caption="แดดบ่ายส่องโดนทีวีกับโซฟาทุกวัน\n\nเนื้อหา")
        self.assertTrue(res["A"]["ok"] and ap["ok"])
        res, ap = self._run(_options(), brief_hook=HOOK, caption="ผ้ารอซักกองข้างเตียงทุกเย็น")
        self.assertFalse(ap["ok"])

    def test_unaligned_images_need_explicit_target(self):
        with tempfile.TemporaryDirectory() as t:
            pkg = _pack(Path(t))
            for n in NAMES[1:]:   # ทำให้รูป 2-4 ต่างจากใบ 1 ทั้งภาพ (กล้องขยับ)
                Image.new("RGB", (640, 640), (0, 0, 0)).save(pkg / "images" / n)
            entries = {n: {"text": f"ภาพ{i}\nมู่ลี่ไม้ลาย"} for i, n in enumerate(NAMES)}
            _c, errs = callout_sets.build_set(pkg, entries)
            self.assertTrue(any("target" in e for e in errs))
            for n in NAMES[1:]:
                entries[n].update({"target": [0.2, 0.3], "avoid": [[0, 0, 0.3, 0.5]]})
            c, errs = callout_sets.build_set(pkg, entries)
            self.assertEqual(errs, [])
            self.assertEqual(c["2-product.png"][0]["avoid"], [[0.0, 0.0, 0.3, 0.5]])
            self.assertEqual(c["2-product.png"][0]["tx"], 0.2)

    def test_missing_recommended_reported(self):
        opts = _options()
        del opts["recommended"]
        res, _ = self._run(opts)
        self.assertFalse(res["recommended"]["ok"])

    def test_missing_set_reported(self):
        with tempfile.TemporaryDirectory() as t:
            pkg = _pack(Path(t))
            (pkg / callout_sets.OPTIONS).write_text(json.dumps({"A": {}}), encoding="utf-8")
            self.assertFalse(callout_sets.apply_set(pkg, "Z")["ok"])
