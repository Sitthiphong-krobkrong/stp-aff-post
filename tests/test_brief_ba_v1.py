"""brief v2 (layout ba-v1): validate + render prompt 2 ชนิด; legacy ต้องไม่เปลี่ยน"""
import unittest

from scripts import brief as b
from scripts.brief import BA_BRIEF_TEMPLATE, BRIEF_TEMPLATE

GOOD = {
    **BA_BRIEF_TEMPLATE,
    "room": "living_room",
    "product": "a white mop with flat head",
    "scene": "on the floor near the sofa",
    "grounding": "wooden floor",
    "shots": {
        "problem": "dusty floor with crumbs, no mop in frame",
        "product": "the mop standing upright",
        "in_use": "a hand holding the mop handle, sweeping the floor",
        "result": "clean shiny floor",
    },
    "changes": {"problem": "add dust and crumbs on the floor, remove the mop", "result": "floor clean and shiny"},
    "size_lock": {"product": "mop handle 120 cm, head 30 cm wide", "anchor": "sofa seat height 45 cm"},
}


class BaV1Validate(unittest.TestCase):
    def test_good_brief_passes(self):
        self.assertEqual(b.validate_brief(GOOD, "", "ba-v1"), [])

    def test_missing_changes_and_bad_edit_base(self):
        bad = {**GOOD, "edit_base": "result", "changes": {"problem": "", "result": "x"}}
        errs = " | ".join(b.validate_brief(bad, "", "ba-v1"))
        self.assertIn("edit_base", errs)
        self.assertIn("changes.problem", errs)

    def test_in_use_needs_hand_and_percent_banned(self):
        bad = {**GOOD, "shots": {**GOOD["shots"], "in_use": "the mop alone", "result": "50% cleaner"}}
        errs = " | ".join(b.validate_brief(bad, "", "ba-v1"))
        self.assertIn("shots.in_use", errs)
        self.assertIn("shots.result", errs)

    def test_size_lock_required_with_units(self):
        errs = " | ".join(b.validate_brief({**GOOD, "size_lock": {"product": "big", "anchor": ""}}, "", "ba-v1"))
        self.assertIn("size_lock.product", errs)
        self.assertIn("size_lock.anchor", errs)

    def test_legacy_brief_still_validated_as_legacy(self):
        self.assertIn("shots.hero: ว่าง", b.validate_brief({**BRIEF_TEMPLATE, "room": "living_room"}))

    def test_brief_layout_resolution(self):
        self.assertEqual(b.brief_layout({}), "legacy")
        self.assertEqual(b.brief_layout({"layout": "ba-v1"}), "ba-v1")
        self.assertEqual(b.brief_layout({"layout": "ba-v1"}, {"layout": "legacy"}), "legacy")


class BaV1Prompts(unittest.TestCase):
    def test_product_prompt_is_gen_from_ref_and_centered(self):
        p = b.build_prompt(GOOD, "product")
        self.assertIn("2-product.png", p)
        self.assertIn("original/ref-512.webp", p)
        self.assertIn("centered in frame", p)

    def test_in_use_not_centered_locked(self):
        self.assertNotIn("centered in frame", b.build_prompt(GOOD, "in_use"))

    def test_edit_prompts_use_base_and_changes_only(self):
        p = b.build_prompt(GOOD, "problem")
        self.assertTrue(p.startswith("Edit the attached scene reference 3-in-use.png."))
        self.assertIn("Keep EXACTLY the same room", p)
        self.assertIn("Change only: add dust and crumbs on the floor, remove the mop.", p)
        self.assertNotIn("ref-512", p)
        r = b.build_prompt({**GOOD, "edit_base": "product"}, "result")
        self.assertIn("2-product.png", r)
        self.assertIn("4-result.png", r)

    def test_size_lock_in_wave1_and_edit_prompts(self):
        for key in ("product", "in_use", "problem", "result"):
            self.assertIn("SIZE LOCK", b.build_prompt(GOOD, key))
            self.assertIn("120 cm", b.build_prompt(GOOD, key))

    def test_render_markdown_orders_files_and_parses(self):
        md = b.render_markdown(GOOD, {"product_type": "", "layout": "ba-v1"}, today="2026-12-18")
        self.assertEqual(list(b.parse_final_prompts(md)), ["1-problem.png", "2-product.png", "3-in-use.png", "4-result.png"])
        self.assertIn("| images/4-result.png |", md)


if __name__ == "__main__":
    unittest.main()


EDIT1 = {
    **b.BA_EDIT1_TEMPLATE,
    "room": "living_room",
    "product": "horizontal wood-look PVC blind",
    "scene": "mounted in the living room window",
    "grounding": "the window frame",
    "used_for": "blocking afternoon sun in the living room",
    "hook": "แดดบ่ายส่องโดนทีวีกับโซฟาทุกวัน",
    "shots": {"problem": "bare window, hard sun patch on the sofa", "product": "", "in_use": "", "result": ""},
    "changes": {"product": "add the blind lowered, slats closed", "in_use": "a hand twists the tilt wand",
                "result": "blind slats tilted open, soft light"},
    "size_lock": {"relation": "the blind fits exactly inside the window frame",
                  "hand_scale": "the hand is about as wide as three slats"},
}


class Edit1Brief(unittest.TestCase):
    def test_good_passes_and_cm_banned(self):
        self.assertEqual(b.validate_brief(EDIT1, "", "ba-v1"), [])
        bad = {**EDIT1, "size_lock": {**EDIT1["size_lock"], "relation": "blind is 100 cm wide"}}
        self.assertIn("size_lock.relation", " | ".join(b.validate_brief(bad, "", "ba-v1")))

    def test_requires_hook_without_exact_price(self):
        errs = " ".join(b.validate_brief({**EDIT1, "hook": ""}, "", b.BA_V1))
        self.assertIn("hook", errs)
        errs = " ".join(b.validate_brief({**EDIT1, "hook": "ไม่ถึง 300 บาท ได้ม่านกันแดดครบ"}, "", b.BA_V1))
        self.assertIn("ราคา", errs)

    def test_image1_prompt_uses_hook(self):
        self.assertIn(EDIT1["hook"], b.build_edit1_prompt(EDIT1, "problem"))

    def test_requires_used_for_and_hand(self):
        bad = {**EDIT1, "used_for": "", "changes": {**EDIT1["changes"], "in_use": "the blind alone"}}
        errs = " | ".join(b.validate_brief(bad, "", "ba-v1"))
        self.assertIn("used_for", errs)
        self.assertIn("changes.in_use", errs)

    def test_prompts_first_gen_and_edits_from_1(self):
        first = b.build_prompt(EDIT1, "problem", "living_room")
        self.assertIn("1-problem.png", first)
        self.assertIn("blocking afternoon sun", first)
        self.assertNotIn(b.REF_PATH, first)
        edit = b.build_prompt(EDIT1, "in_use", "living_room")
        self.assertIn("attached scene image 1-problem.png", edit)
        self.assertIn(b.REF_PATH, edit)
        self.assertIn("SCALE LOCK: the blind fits exactly inside the window frame", edit)
        self.assertNotRegex(edit, r"\d\s*cm")

    def test_render_has_no_plate_and_four_prompts(self):
        md = b.render_markdown(EDIT1, {"item_id": "1", "layout": "ba-v1", "product_name": "x"})
        self.assertIn("gen_mode edit-from-1", md)
        self.assertEqual(list(b.parse_final_prompts(md)), ["1-problem.png", "2-product.png", "3-in-use.png", "4-result.png"])
        self.assertEqual(b.parse_room_plate(md), "")
