import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts import pipeline, verify_link
from scripts.scrape import Product


class PipelineGateTests(unittest.TestCase):
    def test_qa_pending_product_is_deduped(self):
        from types import SimpleNamespace
        fake_repo = SimpleNamespace(
            get_posted_item_ids=lambda: set(),
            close=lambda: None,
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            qa_package = root / "qa-pending" / "2026-12-05_0700-mirror"
            qa_package.mkdir(parents=True)
            (qa_package / "product.json").write_text(json.dumps({
                "item_id": "22642838494", "product_name": "ZAMOTO กระจกห้องน้ำ",
            }))
            with (
                patch.object(pipeline, "READY_DIR", root / "ready"),
                patch.object(pipeline, "PUBLISHED_DIR", root / "published"),
                patch.object(pipeline, "ARCHIVE_DIR", root / "archive"),
                patch.object(pipeline, "CANDIDATES_DIR", root / "candidates"),
                patch.object(pipeline, "QA_PENDING_DIR", root / "qa-pending"),
                patch.object(pipeline, "PUBLISHED_INDEX", root / "published_index.json"),
                patch("scripts.db.sqlite_repo.SQLiteProductRepository", return_value=fake_repo),
            ):
                # qa-pending อยู่ใน "in use" (ไม่ให้ pool หยิบซ้ำ) แต่ไม่ใช่ "posted" จริง
                self.assertIn("22642838494", pipeline._get_in_use_item_ids())
                self.assertNotIn("22642838494", pipeline._get_posted_item_ids())
                self.assertIn("ZAMOTO กระจกห้องน้ำ", pipeline._get_posted_names())

    def test_extract_item_id_from_affiliate_landing_redirect(self):
        url = (
            "https://shopee.co.th/opaanlp/1002524024/22642838494"
            "?utm_content=STPPicks-ZamotoMirrorFB20261205---"
        )
        self.assertEqual(verify_link.extract_item_id_from_url(url), "22642838494")

    def test_parallel_link_results_keep_input_order(self):
        def fake_check(link, item_id):
            if item_id == "first":
                import time
                time.sleep(0.02)
            return verify_link.LinkCheckResult(link, item_id, "", False, "", "test")

        with patch.object(verify_link, "check_link", side_effect=fake_check):
            results = verify_link.check_links_parallel(
                [("link-1", "first"), ("link-2", "second")]
            )
        self.assertEqual([result.expected_item_id for result in results], ["first", "second"])

    def test_assemble_rejects_research_handoff(self):
        with tempfile.TemporaryDirectory() as directory:
            handoff = Path(directory) / "handoff.json"
            handoff.write_text(json.dumps({
                "status": "research_pending_manual_verification",
                "product_count": 1,
                "target_date": "2026-12-04",
                "products": [{"item_id": "20123908637"}],
            }))
            with self.assertRaisesRegex(ValueError, "ยังไม่ผ่าน"):
                pipeline.assemble(str(handoff))

    def test_post_times_match_daily_cadence(self):
        self.assertEqual(pipeline.POST_TIMES, ["12:00", "19:30"])

    def test_prepare_keeps_unverified_lead_outside_candidates(self):
        product = Product(
            name="โต๊ะข้างเตียง", shop_name="shop", affiliate_link="",
            image_urls=["https://example.invalid/image.webp"], item_id="123456789",
            price_range="300-500", commission_rate=10.0,  # 300×10%=30 THB → ผ่าน ฿20 gate
        )

        def fake_download(_product, output_dir):
            image = output_dir / "original" / "img-0.webp"
            image.parent.mkdir(parents=True)
            image.write_bytes(b"reference")
            return [image]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch.object(pipeline, "HANDOFF_DIR", root / ".handoff"),
                patch.object(pipeline, "SCRAPES_DIR", root / "scrapes"),
                patch.object(pipeline, "CANDIDATES_DIR", root / "candidates"),
                patch.object(pipeline, "PUBLISHED_INDEX", root / "published_index.json"),
                patch.object(pipeline, "_load_pool", return_value=[product]),
                patch.object(pipeline, "_get_in_use_item_ids", return_value=set()),
                patch.object(pipeline, "_get_posted_item_ids", return_value=set()),
                patch.object(pipeline, "_get_posted_names", return_value=[]),
                patch.object(pipeline, "_get_published_product_types", return_value=set()),
                patch.object(pipeline, "commission_gate_pass", return_value=(True, "")),
                patch.object(pipeline, "first_sale_gate_pass", return_value=(True, "")),
                patch.object(pipeline, "image_gen_risk_screen", return_value=("green", "")),
                # score ต้องมี — shortlist() ใช้ sp.score ใน _to_entry
                patch.object(pipeline, "rank_products", return_value=[SimpleNamespace(product=product, score=0.5)]),
                patch.object(pipeline, "generate_sub_id_fields", return_value=("STPPicks", "TableSlug", "123456789", "FB20261204")),
                patch.object(pipeline, "download_images", side_effect=fake_download),
                patch.object(pipeline, "check_links_parallel", return_value=[
                    verify_link.LinkCheckResult("", "123456789", "", False, "", "empty link")
                ]),
            ):
                handoff_path = pipeline.prepare("2026-12-04", count=1)

            handoff = json.loads(handoff_path.read_text())
            self.assertEqual(handoff["status"], "research_pending_manual_verification")
            self.assertEqual(handoff["post_times"], ["12:00"])
            self.assertTrue(handoff["products"][0]["output_dir"].startswith(str(root / "scrapes")))
            staged = Path(handoff["products"][0]["output_dir"]) / "product.json"
            self.assertEqual(json.loads(staged.read_text())["reference_images"], handoff["products"][0]["reference_images"])
            self.assertFalse(json.loads(staged.read_text())["affiliate_link_destination_check"]["matched"])
            self.assertFalse((root / "candidates").exists())



# กัน test เขียนทับ data/ab_state.json จริง (prepare เรียก assign_variant)
_ab_patch = None


def setUpModule():
    global _ab_patch
    from unittest import mock as _m

    from scripts import pipeline as _p
    _ab_patch = _m.patch.object(_p, "assign_variant", lambda item_id, **kw: "A")
    _ab_patch.start()


def tearDownModule():
    _ab_patch.stop()

if __name__ == "__main__":
    unittest.main()
