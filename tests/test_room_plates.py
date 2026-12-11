"""room library: mapping, brief lock, plate approve/gen, review grid, room_check"""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image

from scripts import brief as brief_mod
from scripts import gen_images, room_check, room_plates


def _img(path: Path, color, size=64, stripe=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", (size, size), color)
    if stripe:
        for x in range(size // 3):
            for y in range(size):
                im.putpixel((x, y), stripe)
    im.save(path)
    return path


def _brief(**over):
    b = json.loads(json.dumps(brief_mod.BRIEF_TEMPLATE))
    b.update(product="white plastic tissue box", scene="on the coffee table top", grounding="the oak coffee table")
    b["shots"] = {"hero": "box with tissue out", "close_up": "lid texture", "wide_angle": "sofa and table visible",
                  "context": "a hand pulling a tissue"}
    b.update(over)
    return b


class _PlateDir:
    """ชี้ plate_dir ไป tmp เพื่อไม่แตะ assets/rooms จริง"""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.p = patch.object(room_plates, "plate_dir", return_value=self.dir)
        self.p.start()
        return self.dir

    def __exit__(self, *exc):
        self.p.stop()
        self.tmp.cleanup()


class MappingTests(unittest.TestCase):
    def test_every_product_family_maps_to_known_room(self):
        families = [f[0] for f in json.loads(Path("config/product_types.json").read_text(encoding="utf-8"))["families"]]
        rooms = set(room_plates.room_ids())
        cfg = room_plates.load_config()
        missing = [f for f in families if cfg["type_room"].get(f) not in rooms]
        self.assertEqual(missing, [])
        self.assertIn(cfg["anchor_room"], rooms)

    def test_room_for_type_infers_from_name(self):
        self.assertEqual(room_plates.room_for_type("trash_bin"), "kitchen")
        self.assertEqual(room_plates.room_for_type("ถังขยะ 20 ลิตร"), "kitchen")
        self.assertEqual(room_plates.room_for_type(""), "")
        self.assertEqual(room_plates.room_for_type("something unknown"), "")

    def test_plate_prompt_has_lock_and_never(self):
        p = room_plates.plate_prompt("kitchen")
        self.assertIn("EMPTY room", p)
        self.assertIn("Never include:", p)
        self.assertIn("mirror", p)
        self.assertIn("attached living_room plate", p)
        self.assertNotIn("attached living_room plate", room_plates.plate_prompt("living_room"))


class BriefLockTests(unittest.TestCase):
    def test_room_from_product_type_when_blank(self):
        self.assertEqual(brief_mod.validate_brief(_brief(), "tissue_box"), [])
        errs = " | ".join(brief_mod.validate_brief(_brief()))
        self.assertIn("room", errs)

    def test_unknown_room_rejected(self):
        self.assertIn("ไม่รู้จัก", " ".join(brief_mod.validate_brief(_brief(room="garage"))))

    def test_never_list_words_rejected_but_product_word_allowed(self):
        b = _brief(room="living_room", scene="coffee table near the ceiling fan and a mirror")
        errs = " | ".join(brief_mod.validate_brief(b))
        self.assertIn("ceiling fan", errs)
        self.assertIn("mirror", errs)
        led = _brief(room="bedroom", product="round LED mirror with stand", scene="on the desk top")
        led["shots"]["hero"] = "mirror lit on desk"
        self.assertEqual(brief_mod.validate_brief(led), [])

    def test_prompt_contains_locked_scene_and_negatives(self):
        b = _brief(room="living_room")
        hero = brief_mod.build_prompt(b, "hero", "living_room")
        self.assertIn("Locked home scene", hero)
        self.assertIn("ONE wide window on the LEFT wall", hero)
        self.assertIn("Product placement in this room: on the coffee table top", hero)
        self.assertIn("NOT TV", hero)
        self.assertNotIn("attached room plate", hero)
        with_plate = brief_mod.build_prompt(b, "hero", "living_room", "assets/rooms/living_room.png")
        self.assertIn("attached room plate assets/rooms/living_room.png", with_plate)

    def test_render_header_and_parse_plate(self):
        with _PlateDir() as d, tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp)
            (pkg / "product.json").write_text(json.dumps({"item_id": "1", "product_type": "tissue_box"}), encoding="utf-8")
            (pkg / "brief.json").write_text(json.dumps(_brief()), encoding="utf-8")
            self.assertTrue(brief_mod.render_package(pkg)["ok"])
            md = (pkg / "image-generation.md").read_text(encoding="utf-8")
            self.assertIn("**room:** living_room", md)
            self.assertEqual(brief_mod.parse_room_plate(md), "")  # ยังไม่ approve
            _img(d / "living_room.png", (200, 190, 170))
            room_plates.approve(["living_room"])
            with patch.object(room_plates, "ROOT", d.parent):
                brief_mod.render_package(pkg)
            md = (pkg / "image-generation.md").read_text(encoding="utf-8")
            self.assertEqual(brief_mod.parse_room_plate(md), f"{d.name}/living_room.png")
            self.assertIn("attached room plate", md)


class PlateApproveGenTests(unittest.TestCase):
    def test_approve_and_tamper(self):
        with _PlateDir() as d:
            p = _img(d / "kitchen.png", (255, 255, 255))
            self.assertIsNone(room_plates.approved_plate("kitchen"))
            room_plates.approve(["kitchen"])
            self.assertEqual(room_plates.approved_plate("kitchen"), p)
            _img(p, (0, 0, 0))  # regen ทับโดยยังไม่ approve
            self.assertIsNone(room_plates.approved_plate("kitchen"))

    def test_generate_anchor_first_and_archive(self):
        calls = []

        def runner(cmd, **kw):
            calls.append(cmd)
            msg = next(c for c in cmd if "Save the result to exactly " in c)
            out = Path(msg.split("Save the result to exactly ")[1].split(" (create")[0])
            _img(out, (10, 10, 10))
            return SimpleNamespace(returncode=0)

        with _PlateDir() as d:
            res = room_plates.generate(["kitchen", "living_room"], runner=runner)
            self.assertEqual([r["room"] for r in res], ["living_room", "kitchen"])
            self.assertNotIn("-i", calls[0])
            self.assertIn(str(d / "living_room.png"), calls[1])
            res = room_plates.generate(["kitchen"], runner=runner)
            self.assertEqual(res[0]["status"], "exists")
            room_plates.generate(["kitchen"], force=True, runner=runner)
            self.assertTrue((d / "archive" / "kitchen_v1.png").exists())
            review = room_plates.build_review()
            self.assertTrue(review.exists())

    def test_generate_skips_without_anchor(self):
        with _PlateDir():
            res = room_plates.generate(["bathroom"], runner=lambda *a, **k: self.fail("should not run"))
            self.assertEqual(res[0]["status"], "skipped_no_anchor")


class GenImagesPlateTests(unittest.TestCase):
    def test_codex_command_attaches_plate(self):
        items = [{"output_path": "/x/generated/01-hero.png", "prompt": "p", "room_plate": "assets/rooms/kitchen.png"}]
        cmd = gen_images.codex_command(Path("/x"), items)
        self.assertEqual(cmd.count("-i"), 2)
        self.assertIn("room plate (assets/rooms/kitchen.png)", cmd[-1])
        cmd = gen_images.codex_command(Path("/x"), [dict(items[0], room_plate="")])
        self.assertEqual(cmd.count("-i"), 1)


class RoomCheckTests(unittest.TestCase):
    def test_flags_outlier_scene(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            beige, oak = (220, 205, 180), (170, 130, 90)
            imgs = {n: _img(t / n, beige, stripe=oak) for n in room_check.IMAGE_NAMES[:3]}
            imgs["04-context.png"] = _img(t / "04.png", (60, 80, 140))  # ห้องสีฟ้า = ฉากหลุด
            plate = _img(t / "plate.png", beige, stripe=oak)
            res = room_check.check_images(imgs, plate)
            flagged = {f.split(":")[0] for f in res["flags"]}
            self.assertEqual(flagged, {"04-context.png"})
            self.assertNotIn("plate_sim", res["per_image"]["02-close-up.png"])

    def test_consistent_set_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            imgs = {n: _img(t / n, (220, 205, 180), stripe=(170, 130, 90)) for n in room_check.IMAGE_NAMES}
            self.assertEqual(room_check.check_images(imgs)["flags"], [])

    def test_package_missing_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = room_check.check_package(Path(tmp))
            self.assertFalse(res["ok"])


if __name__ == "__main__":
    unittest.main()
