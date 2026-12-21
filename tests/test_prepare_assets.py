"""
Unit tests: caption_lint / brief / prepare_assets — งาน deterministic ที่ตัด AI ออกจาก prepare
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import brief as brief_mod
from scripts import caption_lint, pipeline, prepare_assets

LINK = "https://s.shopee.co.th/AbC123"
GOOD_CAPTION = (
    "ลุกมาตอนเช้าแล้วหาของไม่เจอทุกที\n\nตัวนี้ใช้ดีมาก\n\n• จุดเด่น\n\n#STPPicks #ของใช้ในบ้าน #ShopeeAffiliate\n"
    f"พิกัดสินค้า: {LINK}"
)


def _good_brief(**over) -> dict:
    b = json.loads(json.dumps(brief_mod.BRIEF_TEMPLATE))
    b.update(room="bedroom", product="white plastic storage box with clear lid", scene="clean bedroom shelf",
             grounding="a wooden shelf")
    b["shots"] = {"hero": "box with lid on", "close_up": "lid latch detail",
                  "wide_angle": "shelf and wall visible", "context": "a hand lifting the lid"}
    b.update(over)
    return b


class CaptionLintTests(unittest.TestCase):
    def test_good_caption_passes(self):
        self.assertEqual(caption_lint.lint_caption(GOOD_CAPTION, LINK), [])

    def _codes(self, caption, link=LINK):
        return [c for c, _ in caption_lint.lint_caption(caption, link)]

    def test_wrong_cta(self):
        self.assertIn("CTA_LAST_INVALID", self._codes(GOOD_CAPTION, "https://s.shopee.co.th/other"))

    def test_required_hashtags(self):
        cap = GOOD_CAPTION.replace("#STPPicks", "#อื่นๆ")
        self.assertIn("HASHTAG_REQUIRED_MISSING", self._codes(cap))

    def test_hashtag_count_bounds(self):
        cap = GOOD_CAPTION.replace("#ShopeeAffiliate", "#ShopeeAffiliate #a #b #c #d")
        self.assertIn("HASHTAG_COUNT_INVALID", self._codes(cap))

    def test_banned_emoji_style(self):
        cap = GOOD_CAPTION.replace("ตัวนี้ใช้ดีมาก", "[Style A] ดีที่สุด ✨✨✨ ✅")
        codes = self._codes(cap)
        for code in ("STYLE_LABEL_PRESENT", "BANNED_PHRASE", "EMOJI_TOO_MANY", "BULLET_INVALID"):
            self.assertIn(code, codes)

    def test_lint_package_sync_fixes_cta_and_post(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp)
            (pkg / "product.json").write_text(json.dumps({"affiliate_link": LINK}), encoding="utf-8")
            (pkg / "post.json").write_text(json.dumps({"caption": ""}), encoding="utf-8")
            old = GOOD_CAPTION.replace(LINK, "https://s.shopee.co.th/oldlink")
            (pkg / "caption.txt").write_text(old, encoding="utf-8")
            res = caption_lint.lint_package(pkg, sync=True)
            self.assertTrue(res["ok"], res)
            self.assertTrue(res["synced"])
            self.assertEqual(json.loads((pkg / "post.json").read_text())["caption"], GOOD_CAPTION)
            self.assertTrue((pkg / "caption.txt").read_text().rstrip().endswith(LINK))

    def test_lint_package_without_sync_reports_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp)
            (pkg / "product.json").write_text(json.dumps({"affiliate_link": LINK}), encoding="utf-8")
            (pkg / "post.json").write_text(json.dumps({"caption": "x"}), encoding="utf-8")
            (pkg / "caption.txt").write_text(GOOD_CAPTION, encoding="utf-8")
            res = caption_lint.lint_package(pkg)
            self.assertFalse(res["ok"])
            self.assertEqual(res["errors"][0][0], "CAPTION_MISMATCH")


class BriefTests(unittest.TestCase):
    def test_validate_good(self):
        self.assertEqual(brief_mod.validate_brief(_good_brief()), [])

    def test_validate_errors(self):
        b = _good_brief(scene="", is_electric=True)
        b["shots"]["context"] = "box on shelf"
        b["shots"]["hero"] = "product fills 60% of frame"
        errs = " | ".join(brief_mod.validate_brief(b))
        self.assertIn("scene", errs)
        self.assertIn("hand/forearm", errs)
        self.assertIn("%", errs)
        self.assertIn("cord_exit", errs)

    def test_prompt_has_fixed_blocks_and_keywords(self):
        b = _good_brief(is_electric=True, cord_exit="the back of the base", cord_route="the counter",
                        storage_after_state="3 folded shirts inside")
        hero = brief_mod.build_prompt(b, "hero")
        close = brief_mod.build_prompt(b, "close_up")
        wide = brief_mod.build_prompt(b, "wide_angle")
        self.assertIn(brief_mod.NEGATIVE_BLOCK, hero)
        self.assertIn(brief_mod.CAMERA_BLOCK, hero)
        self.assertIn("power cord visible exiting from the back of the base", close)
        self.assertIn("3 folded shirts inside", hero)
        self.assertNotIn("3 folded shirts inside", close)
        self.assertIn("camera SUBSTANTIALLY closer than 01-hero", close)
        self.assertIn("camera NOTICEABLY farther back than 01-hero", wide)

    def test_render_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp)
            (pkg / "product.json").write_text(json.dumps({"item_id": "1", "product_name": "Box"}), encoding="utf-8")
            (pkg / "brief.json").write_text(json.dumps(_good_brief()), encoding="utf-8")
            res = brief_mod.render_package(pkg)
            self.assertTrue(res["ok"], res)
            md = (pkg / "image-generation.md").read_text(encoding="utf-8")
            self.assertEqual(md.count("```text"), 4)
            self.assertIn("**status:** brief_ready", md)

    def test_render_refuses_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp)
            (pkg / "product.json").write_text("{}", encoding="utf-8")
            (pkg / "brief.json").write_text(json.dumps(brief_mod.BRIEF_TEMPLATE), encoding="utf-8")
            self.assertFalse(brief_mod.render_package(pkg)["ok"])
            self.assertFalse((pkg / "image-generation.md").exists())


class PrepareAssetsTests(unittest.TestCase):
    def test_make_ref_512_keeps_aspect(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "img.png"
            Image.new("RGB", (1024, 800), "red").save(src)
            dest = prepare_assets.make_ref_512(src, Path(tmp) / "original" / "ref-512.webp")
            with Image.open(dest) as im:
                self.assertEqual(im.size, (512, 400))
                self.assertEqual(im.format, "WEBP")

    def test_shop_id_from_url(self):
        self.assertEqual(prepare_assets.shop_id_from_url("https://shopee.co.th/x-i.987.123?a", "123"), "987")
        self.assertEqual(prepare_assets.shop_id_from_url("https://shopee.co.th/product/55/123", "123"), "55")
        self.assertEqual(prepare_assets.shop_id_from_url("https://shopee.co.th/product/55/999", "123"), "")

    def test_generate_link_without_cookie(self):
        link, reason = prepare_assets.generate_sub_id_link("1", "2", ("a", "b", "c", "d"), Path("/nonexistent"))
        self.assertIsNone(link)
        self.assertEqual(reason, "cookie_file_missing")

    def test_skeleton_and_queue(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp)
            (pkg / "original").mkdir()
            Image.new("RGB", (600, 600)).save(pkg / "original" / "ref-512.webp")
            pd = {"item_id": "123", "name": "Box", "affiliate_link": LINK, "sub_id": "S",
                  "target_post_date": "2026-12-12", "target_post_time": "12:00",
                  "image_urls": ["https://down-th.img.susercontent.com/x"],
                  "affiliate_link_status": "sub_id_link_ok", "layout": "legacy",
                  "affiliate_link_destination_check": {
                      "matched": True, "sub_id_match": True,
                      "checked_at": __import__("datetime").datetime.now(__import__("zoneinfo").ZoneInfo("Asia/Bangkok")).isoformat()}}
            prepare_assets.write_skeleton(pkg, pd)
            post = json.loads((pkg / "post.json").read_text(encoding="utf-8"))
            self.assertIs(post["publish_allowed"], False)
            self.assertEqual(post["package_type"], "production_qa_pending")
            self.assertEqual(post["product_name"], "Box")
            product = json.loads((pkg / "product.json").read_text(encoding="utf-8"))
            self.assertEqual(product["listing_reference_img_path"], "original/ref-512.webp")
            self.assertTrue((pkg / "brief.json").exists())

            st = prepare_assets.queue_state(pkg)
            self.assertTrue(st["checks"]["ref_512"])
            self.assertTrue(st["checks"]["sub_id_link"])
            self.assertFalse(st["checks"]["caption"])
            self.assertIn("caption", st["next"])

            (pkg / "caption.txt").write_text(GOOD_CAPTION, encoding="utf-8")
            (pkg / "brief.json").write_text(json.dumps(_good_brief()), encoding="utf-8")
            brief_mod.render_package(pkg)
            st = prepare_assets.queue_state(pkg)
            self.assertTrue(st["checks"]["caption"] and st["checks"]["brief"])
            # item ID ตรงอย่างเดียวไม่พอ — ต้องมีหลักฐาน offer สดก่อนเข้าคิว Codex
            self.assertFalse(st["checks"]["offer_live"])
            self.assertIn("offer", st["next"])
            prepare_assets.record_offer_check(pkg, mode="normal", variant="ดำ", variant_price=199,
                                              in_stock=True, commission_rate=8)
            st = prepare_assets.queue_state(pkg)
            self.assertIn("Codex", st["next"])

    def test_skeleton_does_not_overwrite_brief(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp)
            (pkg / "brief.json").write_text('{"product": "kept"}', encoding="utf-8")
            prepare_assets.write_skeleton(pkg, {"item_id": "1", "name": "n"})
            self.assertEqual(json.loads((pkg / "brief.json").read_text())["product"], "kept")


class AttachSubIdLinkTests(unittest.TestCase):
    def setUp(self):
        # ทางเดิม (cookie GraphQL) เปิดด้วย STP_COOKIE_LINK=1 เท่านั้น
        env = patch.dict("os.environ", {"STP_COOKIE_LINK": "1"})
        env.start()
        self.addCleanup(env.stop)

    def test_default_skips_cookie_graphql(self):
        pd = self._pd()
        with patch.dict("os.environ", {"STP_COOKIE_LINK": "0"}), \
                patch.object(pipeline, "generate_sub_id_link") as gen:
            pipeline._attach_sub_id_link(pd, SimpleNamespace(final_url=""))
        gen.assert_not_called()
        self.assertEqual(pd["affiliate_link_status"], "pending_sub_id_link: use offer_snippet")

    def _pd(self):
        return {"item_id": "123", "affiliate_link": "https://s.shopee.co.th/db",
                "sub_id_1": "STPPicks", "sub_id_2": "Box", "sub_id_3": "123", "sub_id_4": "FB20261212"}

    def test_success_replaces_link(self):
        pd = self._pd()
        vr = SimpleNamespace(final_url="https://shopee.co.th/a-i.77.123")
        new_res = SimpleNamespace(matched=True, to_dict=lambda: {"matched": True})
        with patch.object(pipeline, "generate_sub_id_link", return_value=(LINK, "ok")) as gen, \
                patch.object(pipeline, "check_links_parallel", return_value=[new_res]):
            pipeline._attach_sub_id_link(pd, vr)
        self.assertEqual(gen.call_args.args[1], "77")
        self.assertEqual(pd["affiliate_link"], LINK)
        self.assertEqual(pd["affiliate_link_status"], "sub_id_link_ok")
        self.assertEqual(pd["shop_id"], "77")

    def test_verify_fail_keeps_old_link(self):
        pd = self._pd()
        bad = SimpleNamespace(matched=False, to_dict=lambda: {"matched": False})
        with patch.object(pipeline, "generate_sub_id_link", return_value=(LINK, "ok")), \
                patch.object(pipeline, "check_links_parallel", return_value=[bad]):
            pipeline._attach_sub_id_link(pd, SimpleNamespace(final_url=""))
        self.assertEqual(pd["affiliate_link"], "https://s.shopee.co.th/db")
        self.assertEqual(pd["affiliate_link_status"], "sub_id_link_verify_failed")

    def test_no_cookie_marks_pending(self):
        pd = self._pd()
        with patch.object(pipeline, "generate_sub_id_link", return_value=(None, "cookie_file_missing")):
            pipeline._attach_sub_id_link(pd, SimpleNamespace(final_url=""))
        self.assertEqual(pd["affiliate_link_status"], "pending_sub_id_link: cookie_file_missing")


if __name__ == "__main__":
    unittest.main()


class CookieCheckTests(unittest.TestCase):
    def test_no_probe(self):
        ok, reason = prepare_assets.check_cookie(Path("/nonexistent"), None)
        self.assertFalse(ok)
        self.assertIn("no_probe_item", reason)

    def test_uses_generate_link(self):
        with patch.object(prepare_assets, "generate_sub_id_link", return_value=(LINK, "ok")) as gen:
            self.assertEqual(prepare_assets.check_cookie(Path("c.json"), ("123", "77")), (True, "ok"))
        self.assertEqual(gen.call_args.args[:2], ("123", "77"))
        with patch.object(prepare_assets, "generate_sub_id_link", return_value=(None, "gql_error: HTTPError")):
            self.assertEqual(prepare_assets.check_cookie(Path("c.json"), ("1", "2")), (False, "gql_error: HTTPError"))

    def test_find_probe_item_latest_with_shop_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, data in (("2026-12-01_1200-a", {"item_id": "1", "shop_id": "10"}),
                               ("2026-12-02_1200-b", {"item_id": "2", "shop_id": "20"}),
                               ("2026-12-03_1200-c", {"item_id": "3"})):
                (root / name).mkdir()
                (root / name / "product.json").write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(prepare_assets.find_probe_item([root / "missing", root]), ("2", "20"))


class HookLintTests(unittest.TestCase):
    """insights: โพสต์ 'พิกัด : ลิงก์' อย่างเดียวได้ 0 คลิก — ต้องมี hook เล่าสถานการณ์ + เนื้อหา"""

    def _codes(self, caption):
        from scripts.caption_lint import lint_caption
        return {c for c, _ in lint_caption(caption, LINK)}

    def test_link_only_caption_rejected(self):
        self.assertIn("HOOK_MISSING", self._codes(f"พิกัดสินค้า: {LINK}"))

    def test_hook_must_not_be_link_or_hashtag_line(self):
        self.assertIn("HOOK_MISSING", self._codes(f"{LINK}\n\nตัวนี้ใช้ดี\n\n#STPPicks #a #ShopeeAffiliate\nพิกัดสินค้า: {LINK}"))

    def test_short_hook_and_thin_body_rejected(self):
        codes = self._codes(f"ดีมาก\n\n#STPPicks #a #ShopeeAffiliate\nพิกัดสินค้า: {LINK}")
        self.assertIn("HOOK_TOO_SHORT", codes)
        self.assertIn("BODY_TOO_THIN", codes)

    def test_situation_hook_with_body_passes(self):
        self.assertEqual(self._codes(GOOD_CAPTION), set())


class HookTypeTests(unittest.TestCase):
    def _codes(self, hook):
        cap = f"{hook}\n\nตัวนี้ใช้ดีมาก\n\n• จุดเด่น\n\n#STPPicks #ของใช้ในบ้าน #ShopeeAffiliate\nพิกัดสินค้า: {LINK}"
        return [c for c, _ in caption_lint.lint_caption(cap, LINK)]

    def test_generic_opener_rejected(self):
        for h in ("แนะนำถังขยะใบใหญ่สำหรับบ้าน", "สินค้าใหม่ ถังขยะมีล้อเลื่อน", "ต้องมีติดบ้านไว้เลยนะ"):
            self.assertIn("HOOK_GENERIC", self._codes(h))

    def test_scenario_hook_not_generic(self):
        self.assertNotIn("HOOK_GENERIC", self._codes("ขยะเต็มทีไรก็ต้องออกแรงยกจนเหนื่อย"))

    def test_classify(self):
        c = caption_lint.classify_hook
        self.assertEqual(c("เคยไหม ตากผ้าเสร็จแล้วราวหักกลางคัน"), "question")
        self.assertEqual(c("อยากให้ห้องดูโปร่ง แต่ไม่อยากรื้อของทั้งห้อง"), "wish_but")
        self.assertEqual(c("ขยะเต็มทีไรก็ต้องออกแรงยกจนเหนื่อย"), "recurring")
        self.assertEqual(c("หน้าฝนมาทีไร รองเท้าเปียก"), "recurring")
        self.assertEqual(c("หน้าฝนรองเท้าเปียกไม่มีที่วาง"), "season")
        self.assertEqual(c("ลุกมาตอนเช้าแล้วหาของไม่เจอ"), "moment")
        self.assertEqual(c("แนะนำของดี"), "generic")
        self.assertEqual(c("ห้องนี้โล่งดี"), "other")


class NewPackDefaultLayout(unittest.TestCase):
    def test_new_pack_is_ba_v1_with_ba_brief_and_existing_layout_kept(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            pkg = Path(d)
            pd = {"item_id": "1", "name": "Box", "product_type": "storage_box"}
            prepare_assets.write_skeleton(pkg, pd)
            self.assertEqual(json.loads((pkg / "product.json").read_text(encoding="utf-8"))["layout"], "ba-v1")
            self.assertIn("size_lock", json.loads((pkg / "brief.json").read_text(encoding="utf-8")))
            (pkg / "product.json").write_text(json.dumps({"layout": "legacy"}), encoding="utf-8")
            prepare_assets.write_skeleton(pkg, pd)
            self.assertEqual(json.loads((pkg / "product.json").read_text(encoding="utf-8"))["layout"], "legacy")
