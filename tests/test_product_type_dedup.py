"""
Tests: product_type family normalize + dedup ข้าม stage (scheduled / candidates)
regression ของสินค้าซ้ำที่หลุด: portable_fan x2, Hatari standing_fan, shirt x2, cup x3
"""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts import pipeline
from scripts.backfill_product_type import apply_index, plan_db, plan_index
from scripts.db.sqlite_repo import SQLiteProductRepository
from scripts.product_type import infer_type_family, normalize_product_type, type_key
from scripts.scrape import Product


class ProductTypeFamilyTests(unittest.TestCase):
    def test_fan_variants_share_family(self):
        for raw in ("portable_fan", "standing_fan", "GOOJODOQ พัดลมตั้งโต๊ะความเร็วสูง", "Hatari พัดลมปรับระดับ"):
            self.assertEqual(type_key(raw), "fan", raw)

    def test_cup_variants_share_family(self):
        for raw in ("coffee_mug", "thermal_cup", "Stainless steel vacuum insulated coffee cup 780ml",
                    "CIVAGO แก้วกาแฟสแตนเลส"):
            self.assertEqual(type_key(raw), "cup", raw)

    def test_shirt_variants_share_family(self):
        self.assertEqual(type_key("mandarin_collar_shirt"), "shirt")
        self.assertEqual(type_key("mandarin_collar_shirt_short_sleeve"), "shirt")
        self.assertEqual(type_key("", "Pupa Men เชิ้ตคอจีนแขนยาว"), "shirt")

    def test_tissue_box_not_confused_with_tissue_paper(self):
        self.assertEqual(infer_type_family("BHQ กล่องทิชชู่ หินอ่อน"), "tissue_box")
        self.assertEqual(infer_type_family("ทิชชู่ POP เล็ก แบบเหนียวนุ่ม"), "tissue_paper")

    def test_air_fryer_liner_not_confused_with_cooker(self):
        self.assertEqual(infer_type_family("Seagull ซิลิโคนรองหม้อทอดไร้น้ำมัน"), "air_fryer_liner")
        self.assertEqual(infer_type_family("electric_multi_cooker"), "cooker")

    def test_english_keyword_uses_word_boundary(self):
        # "fan" ต้องไม่ match "fancy", "cup" ต้องไม่ match "cupboard"
        self.assertNotEqual(infer_type_family("fancy cupboard"), "fan")
        self.assertNotEqual(infer_type_family("fancy cupboard"), "cup")

    def test_unknown_short_slug_kept(self):
        self.assertEqual(normalize_product_type("Widget_Thing"), "widget_thing")

    def test_unknown_long_description_dropped(self):
        self.assertEqual(normalize_product_type("some very long free text description here"), "")

    def test_empty(self):
        self.assertEqual(type_key("", ""), "")


class BlockedTypesAcrossStagesTests(unittest.TestCase):
    """_get_published_product_types ต้องรวม scheduled + candidates (เคสพัดลม Hatari)"""

    def _write_pkg(self, base: Path, folder: str, data: dict) -> None:
        d = base / folder
        d.mkdir(parents=True)
        (d / "product.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def test_scheduled_and_candidates_block_same_family(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "published_index.json").write_text(json.dumps([
                {"item_id": "1", "product_type": "portable_fan"},
            ]))
            self._write_pkg(root / "scheduled", "2026-12-11_1200-hatari-fan",
                            {"item_id": "2", "product_type": "standing_fan"})
            self._write_pkg(root / "candidates" / "2026-12-13", "3-cup",
                            {"item_id": "3", "name": "แก้วกาแฟเก็บความเย็น"})
            with (
                patch.object(pipeline, "PUBLISHED_INDEX", root / "published_index.json"),
                patch.object(pipeline, "READY_DIR", root / "ready"),
                patch.object(pipeline, "SCHEDULED_DIR", root / "scheduled"),
                patch.object(pipeline, "CANDIDATES_DIR", root / "candidates"),
                patch.object(pipeline, "QA_PENDING_DIR", root / "qa"),
                patch.object(pipeline, "PUBLISHED_DIR", root / "published"),
            ):
                blocked = pipeline._get_published_product_types()
                names = pipeline._get_posted_names()
        self.assertEqual(blocked, {"fan", "cup"})
        self.assertIn("แก้วกาแฟเก็บความเย็น", names)

    def test_shortlist_skips_product_whose_name_infers_blocked_family(self):
        p = Product(
            name="Hatari พัดลมตั้งพื้น 16 นิ้ว", shop_name="s", affiliate_link="",
            item_id="999", price_range="199", commission_rate=10.0, sales_count=5000, rating=4.9,
        )
        with (
            patch.object(pipeline, "_load_pool", return_value=[p]),
            patch.object(pipeline, "_get_posted_item_ids", return_value=set()),
            patch.object(pipeline, "_get_in_use_item_ids", return_value=set()),
            patch.object(pipeline, "_get_posted_names", return_value=[]),
            patch.object(pipeline, "_get_published_product_types", return_value={"fan"}),
            patch.object(pipeline, "image_gen_risk_screen", return_value=("green", "")),
        ):
            result = pipeline.shortlist(count=1, spares=0, mode="normal")
        self.assertEqual(result.primaries, [])
        self.assertEqual(result.skip_summary.get("product_type_dup"), 1)

    def test_name_similar_ignored_when_families_differ(self):
        """รองหม้อทอด (air_fryer_liner) ต้องไม่ถูกตัดเพราะชื่อคล้ายหม้อไฟฟ้า (cooker)"""
        p = Product(
            name="Seagull ซิลิโคนรองหม้อทอดไร้น้ำมัน", shop_name="s", affiliate_link="",
            item_id="888", price_range="87", commission_rate=10.0, sales_count=40000, rating=4.9,
        )
        scored = [SimpleNamespace(product=p, score=1.0)]
        with (
            patch.object(pipeline, "_load_pool", return_value=[p]),
            patch.object(pipeline, "_get_posted_item_ids", return_value=set()),
            patch.object(pipeline, "_get_in_use_item_ids", return_value=set()),
            patch.object(pipeline, "_get_posted_names", return_value=["Seagull หม้อไฟฟ้าอเนกประสงค์ 4 ลิตร"]),
            patch.object(pipeline, "_get_published_product_types", return_value=set()),
            patch.object(pipeline, "image_gen_risk_screen", return_value=("green", "")),
            patch.object(pipeline, "rank_products", return_value=scored),
        ):
            result = pipeline.shortlist(count=1, spares=0, mode="first_sale")
        self.assertEqual(len(result.primaries), 1, result.skip_summary)

    def test_check_candidate_uses_family(self):
        with (
            patch.object(pipeline, "_get_in_use_item_ids", return_value=set()),
            patch.object(pipeline, "_get_published_product_types", return_value={"fan"}),
        ):
            self.assertFalse(pipeline.check_candidate("123", "standing_fan"))
            self.assertTrue(pipeline.check_candidate("123", "drain_unclogger"))


class RepoProductTypeTests(unittest.TestCase):
    def test_save_infers_and_roundtrips_product_type(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = SQLiteProductRepository(Path(directory) / "t.db")
            try:
                batch_id = repo.save_batch([
                    Product(name="ถังขยะแยกประเภทมีล้อ", shop_name="s", affiliate_link="", item_id="1"),
                    Product(name="x", shop_name="s", affiliate_link="", item_id="2", product_type="custom_slug"),
                ])
                got = {p.item_id: p.product_type for p in repo.get_batch(batch_id)}
            finally:
                repo.close()
        self.assertEqual(got, {"1": "trash_bin", "2": "custom_slug"})


class BackfillPlanTests(unittest.TestCase):
    def test_index_normalize_keeps_raw(self):
        entries = [{"item_id": "1", "product_type": "portable_fan"}, {"item_id": "2", "product_type": "fan"}]
        changes = plan_index(entries)
        self.assertEqual(changes, [(0, "portable_fan", "fan")])
        out = apply_index(entries, changes)
        self.assertEqual(out[0], {"item_id": "1", "product_type": "fan", "product_type_raw": "portable_fan"})
        self.assertEqual(entries[0]["product_type"], "portable_fan")  # ไม่แก้ input

    def test_db_plan_prefers_index_type(self):
        plan = plan_db([(1, "10", "อะไรก็ได้"), (2, "20", "พัดลมพกพา"), (3, "30", "ของแปลก")], {"10": "cup"})
        self.assertEqual(plan, [(1, "cup"), (2, "fan")])


if __name__ == "__main__":
    unittest.main()
