import json
import tempfile
import unittest
from pathlib import Path

from scripts import stage_rules
from scripts.brief import BRIEF_TEMPLATE


class StageRulesTest(unittest.TestCase):
    def test_every_stage_file_exists_and_core_always_first(self):
        for stage in stage_rules.STAGES:
            text = stage_rules.bundle(stage)
            self.assertTrue(text.startswith("<!-- rules/core.md -->"))
            for rel in stage_rules.STAGES[stage]:
                self.assertIn(f"<!-- {rel} -->", text)

    def test_alias_and_unknown(self):
        self.assertEqual(stage_rules.resolve_stage("image"), "brief")
        with self.assertRaises(KeyError):
            stage_rules.resolve_stage("nope")

    def test_skill_frontmatter_stripped(self):
        self.assertNotIn("name: stp-affiliate-caption", stage_rules.bundle("caption"))

    def test_stage_bundle_smaller_than_all_rules(self):
        total = sum(len(p.read_text(encoding="utf-8")) for p in Path("rules").glob("*.md"))
        for stage in ("caption", "brief", "qa", "schedule"):
            self.assertLess(len(stage_rules.bundle(stage)), total)

    def _pkg(self, d, caption, brief):
        pkg = Path(d)
        link = "https://s.shopee.co.th/abc"
        (pkg / "product.json").write_text(json.dumps({"affiliate_link": link, "product_type": "fan", "name": "x"}), encoding="utf-8")
        (pkg / "post.json").write_text(json.dumps({"caption": caption}), encoding="utf-8")
        (pkg / "caption.txt").write_text(caption, encoding="utf-8")
        (pkg / "brief.json").write_text(json.dumps(brief), encoding="utf-8")
        return pkg

    def test_check_pack_reports_both_and_is_read_only(self):
        with tempfile.TemporaryDirectory() as d:
            pkg = self._pkg(d, "bad", dict(BRIEF_TEMPLATE))
            before = (pkg / "post.json").read_text(encoding="utf-8")
            r = stage_rules.check_pack(pkg)
            self.assertFalse(r["ok"])
            self.assertFalse(r["caption"]["ok"])
            self.assertTrue(any("product" in e for e in r["brief"]["errors"]))
            self.assertEqual(before, (pkg / "post.json").read_text(encoding="utf-8"))

    def test_brief_context_has_room_and_template(self):
        with tempfile.TemporaryDirectory() as d:
            pkg = self._pkg(d, "x", dict(BRIEF_TEMPLATE))
            ctx = stage_rules.brief_context(pkg)
            self.assertEqual(ctx["room"], "living_room")
            self.assertTrue(ctx["room_zones"])
            self.assertIn("shots", ctx["current_brief"])


if __name__ == "__main__":
    unittest.main()


class HookGuideLoadedTests(unittest.TestCase):
    def test_caption_brief_qa_load_hook_guide_and_brief_qa_load_examples(self):
        for stage in ("caption", "brief", "qa"):
            self.assertIn("rules/hook-callout-guide.md", stage_rules.STAGES[stage])
        for stage in ("brief", "qa"):
            self.assertIn("rules/hook-callout-examples.md", stage_rules.STAGES[stage])
