"""
Unit tests for T03 — SQLite deduplication in pipeline.py
ตรวจ identity ตาม item_id, name similarity, และ DB error หยุดปลอดภัย
"""

import contextlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import pipeline


class ItemIdDedupTests(unittest.TestCase):
    """สินค้าเดียวกันต่าง affiliate URL ไม่สร้างงานซ้ำ — identity = item_id"""

    def _patch_dirs(self, stack: contextlib.ExitStack, root: Path):
        for attr, path in (
            ("READY_DIR", root / "ready"),
            ("PUBLISHED_DIR", root / "published"),
            ("ARCHIVE_DIR", root / "archive"),
            ("CANDIDATES_DIR", root / "candidates"),
            ("QA_PENDING_DIR", root / "qa-pending"),
        ):
            stack.enter_context(patch.object(pipeline, attr, path))

    def test_same_item_id_different_affiliate_url_is_deduped(self):
        """item_id เดียวกัน affiliate_link ต่างกัน → ต้องอยู่ใน posted set"""
        with tempfile.TemporaryDirectory() as d, contextlib.ExitStack() as stack:
            root = Path(d)
            published = root / "published" / "2026-12-01-some-product"
            published.mkdir(parents=True)
            (published / "product.json").write_text(json.dumps({
                "item_id": "99887766554",
                "affiliate_link": "https://shp.ee/OLD_LINK",
            }))
            self._patch_dirs(stack, root)
            mock_repo = MagicMock()
            mock_repo.get_posted_item_ids.return_value = set()
            stack.enter_context(patch("scripts.db.sqlite_repo.SQLiteProductRepository", return_value=mock_repo))
            ids = pipeline._get_posted_item_ids()
        self.assertIn("99887766554", ids)

    def test_in_use_includes_all_stages(self):
        """_get_in_use_item_ids ต้องรวมทุก stage รวม candidates และ qa-pending"""
        with tempfile.TemporaryDirectory() as d, contextlib.ExitStack() as stack:
            root = Path(d)
            stages = {
                "ready/pkg-a": "111",
                "published/pkg-b": "222",
                "archive/pkg-c": "333",
                "candidates/2026-12-01/pkg-d": "444",
                "qa-pending/pkg-e": "555",
            }
            for rel_path, item_id in stages.items():
                folder = root / rel_path
                folder.mkdir(parents=True)
                (folder / "product.json").write_text(json.dumps({"item_id": item_id}))
            self._patch_dirs(stack, root)
            mock_repo = MagicMock()
            mock_repo.get_posted_item_ids.return_value = set()
            stack.enter_context(patch("scripts.db.sqlite_repo.SQLiteProductRepository", return_value=mock_repo))
            ids = pipeline._get_in_use_item_ids()
        for expected_id in stages.values():
            self.assertIn(expected_id, ids)

    def test_posted_excludes_candidates_and_qa_pending(self):
        """_get_posted_item_ids ต้องไม่รวม candidates และ qa-pending"""
        with tempfile.TemporaryDirectory() as d, contextlib.ExitStack() as stack:
            root = Path(d)
            # candidate และ qa-pending ที่ยังไม่โพสต์
            (root / "candidates" / "2026-12-08" / "pkg-c").mkdir(parents=True)
            (root / "candidates" / "2026-12-08" / "pkg-c" / "product.json").write_text(
                json.dumps({"item_id": "CANDIDATE_ID"})
            )
            (root / "qa-pending" / "pkg-q").mkdir(parents=True)
            (root / "qa-pending" / "pkg-q" / "product.json").write_text(
                json.dumps({"item_id": "QA_PENDING_ID"})
            )
            self._patch_dirs(stack, root)
            mock_repo = MagicMock()
            mock_repo.get_posted_item_ids.return_value = set()
            stack.enter_context(patch("scripts.db.sqlite_repo.SQLiteProductRepository", return_value=mock_repo))
            ids = pipeline._get_posted_item_ids()
        self.assertNotIn("CANDIDATE_ID", ids)
        self.assertNotIn("QA_PENDING_ID", ids)

    def test_db_ids_merged_with_file_ids(self):
        """item_id จาก DB ต้องรวมกับ item_id จากไฟล์"""
        with tempfile.TemporaryDirectory() as d, contextlib.ExitStack() as stack:
            root = Path(d)
            pub = root / "published" / "pkg"
            pub.mkdir(parents=True)
            (pub / "product.json").write_text(json.dumps({"item_id": "FILE_ID"}))
            self._patch_dirs(stack, root)
            mock_repo = MagicMock()
            mock_repo.get_posted_item_ids.return_value = {"DB_ID"}
            stack.enter_context(patch("scripts.db.sqlite_repo.SQLiteProductRepository", return_value=mock_repo))
            ids = pipeline._get_posted_item_ids()
        self.assertIn("FILE_ID", ids)
        self.assertIn("DB_ID", ids)

    def test_posted_db_error_raises_runtime_error(self):
        """_get_posted_item_ids DB error ต้องไม่กลืน — raise RuntimeError"""
        with tempfile.TemporaryDirectory() as d, contextlib.ExitStack() as stack:
            root = Path(d)
            self._patch_dirs(stack, root)
            mock_repo = MagicMock()
            mock_repo.get_posted_item_ids.side_effect = Exception("DB locked")
            stack.enter_context(patch("scripts.db.sqlite_repo.SQLiteProductRepository", return_value=mock_repo))
            with self.assertRaises(RuntimeError) as ctx:
                pipeline._get_posted_item_ids()
        self.assertIn("DB error", str(ctx.exception))

    def test_in_use_db_error_raises_runtime_error(self):
        """_get_in_use_item_ids DB error ต้องไม่กลืน — raise RuntimeError"""
        with tempfile.TemporaryDirectory() as d, contextlib.ExitStack() as stack:
            root = Path(d)
            self._patch_dirs(stack, root)
            mock_repo = MagicMock()
            mock_repo.get_posted_item_ids.side_effect = Exception("DB locked")
            stack.enter_context(patch("scripts.db.sqlite_repo.SQLiteProductRepository", return_value=mock_repo))
            with self.assertRaises(RuntimeError) as ctx:
                pipeline._get_in_use_item_ids()
        self.assertIn("DB error", str(ctx.exception))


class NameSimilarityDedupTests(unittest.TestCase):
    """ตรวจ _names_similar() ครอบ product types ที่ใกล้เคียงกัน"""

    def test_same_product_type_thai_keyword(self):
        """สินค้าประเภทเดียวกัน keyword ตรง → similar"""
        self.assertTrue(pipeline._names_similar("โซฟา 3 ที่นั่ง สีเทา", "โซฟาหนัง L-shape"))

    def test_same_product_type_english_keyword(self):
        """สินค้าประเภทเดียวกัน English keyword → similar"""
        self.assertTrue(pipeline._names_similar("Bluetooth Speaker ลำโพง", "Mini Speaker กันน้ำ"))

    def test_different_product_types_not_similar(self):
        """สินค้าต่างประเภท → not similar"""
        self.assertFalse(pipeline._names_similar("โซฟา 3 ที่นั่ง", "หม้อแรงดัน electric"))

    def test_exact_model_name_similar(self):
        """ชื่อ model เดียวกัน → similar (exact token match)"""
        self.assertTrue(pipeline._names_similar("CIVAGO แก้วกาแฟ 780ml", "CIVAGO Tumbler 26oz ฝาแดง"))

    def test_unrelated_short_names_not_similar(self):
        """ชื่อสั้น 2 ตัวที่ไม่เกี่ยวกัน → not similar"""
        self.assertFalse(pipeline._names_similar("ถ้วย", "ร่ม"))


if __name__ == "__main__":
    unittest.main()
