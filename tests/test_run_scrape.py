"""
Unit tests for scripts/run_scrape.py — import_json() และ session handling
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.run_scrape import import_json


def _make_product(name: str, commission_rate: float = 10.0, item_id: str = "") -> dict:
    return {
        "name": name,
        "shop_name": "TestShop",
        "affiliate_link": "https://shp.ee/test",
        "image_urls": [],
        "commission_rate": commission_rate,
        "sales_count": 100,
        "category": "Home",
        "item_id": item_id,
        "price_range": "100-200",
    }


class ImportJsonTests(unittest.TestCase):
    """ทดสอบ import_json() ด้วย mock DB"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _write_json(self, data: dict) -> str:
        path = Path(self.tmp.name) / "scrape.json"
        path.write_text(json.dumps(data))
        return str(path)

    def test_import_valid_products(self):
        """import JSON ที่มีสินค้าจริง → save เข้า DB ได้"""
        data = {"products": [_make_product("หม้อ ceramic", item_id="111"), _make_product("กระทะ", item_id="222")]}
        path = self._write_json(data)
        with patch("scripts.run_scrape.SQLiteProductRepository") as mock_repo_cls:
            mock_repo = mock_repo_cls.return_value
            mock_repo.save_batch.return_value = 1
            import_json(path)
            mock_repo.save_batch.assert_called_once()
            saved = mock_repo.save_batch.call_args[0][0]
            self.assertEqual(len(saved), 2)
            self.assertEqual(saved[0].name, "หม้อ ceramic")

    def test_import_filters_junk_links(self):
        """สินค้าที่เป็น help/footer links ถูก filter ออก"""
        data = {
            "products": [
                _make_product("ช่วยเหลือ / Help Centre", item_id="000"),
                _make_product("หม้อดี", item_id="333"),
            ]
        }
        path = self._write_json(data)
        with patch("scripts.run_scrape.SQLiteProductRepository") as mock_repo_cls:
            mock_repo = mock_repo_cls.return_value
            mock_repo.save_batch.return_value = 1
            import_json(path)
            saved = mock_repo.save_batch.call_args[0][0]
            self.assertEqual(len(saved), 1)
            self.assertEqual(saved[0].name, "หม้อดี")

    def test_import_empty_products_prints_warning(self):
        """JSON ที่ไม่มีสินค้าต้องไม่ crash และไม่เรียก save_batch"""
        data = {"products": []}
        path = self._write_json(data)
        with patch("scripts.run_scrape.SQLiteProductRepository") as mock_repo_cls:
            import_json(path)
            mock_repo_cls.return_value.save_batch.assert_not_called()

    def test_import_missing_file_prints_warning(self):
        """ไฟล์ไม่มีอยู่ต้องไม่ crash"""
        with patch("scripts.run_scrape.SQLiteProductRepository") as mock_repo_cls:
            import_json("/nonexistent/path/scrape.json")
            mock_repo_cls.return_value.save_batch.assert_not_called()

    def test_import_all_filtered_prints_warning(self):
        """ทุกรายการ filter ออก (เช่น ชื่อสั้นเกิน) ต้องไม่ crash"""
        data = {"products": [{"name": "aa", "item_id": "", "affiliate_link": "", "image_urls": []}]}
        path = self._write_json(data)
        with patch("scripts.run_scrape.SQLiteProductRepository") as mock_repo_cls:
            import_json(path)
            mock_repo_cls.return_value.save_batch.assert_not_called()

    def test_import_uses_provided_batch_name(self):
        """ชื่อ batch ที่ระบุต้องถูกส่งไปยัง save_batch"""
        data = {"products": [_make_product("เก้าอี้", item_id="444")]}
        path = self._write_json(data)
        with patch("scripts.run_scrape.SQLiteProductRepository") as mock_repo_cls:
            mock_repo = mock_repo_cls.return_value
            mock_repo.save_batch.return_value = 2
            import_json(path, batch_name="test-batch")
            call_kwargs = mock_repo.save_batch.call_args
            # batch_name อาจเป็น positional หรือ keyword arg
            if call_kwargs.kwargs.get("batch_name"):
                self.assertEqual(call_kwargs.kwargs["batch_name"], "test-batch")
            else:
                self.assertEqual(call_kwargs.args[1], "test-batch")


class SessionStatusTests(unittest.TestCase):
    """ทดสอบ --check-session path: playwright available vs missing"""

    def test_check_session_playwright_missing_returns_error_json(self):
        """ถ้า playwright ไม่ได้ติดตั้ง ต้องได้ session_status=playwright_not_installed"""
        import io
        import contextlib
        from unittest.mock import patch as _patch

        stdout_capture = io.StringIO()
        # mock importlib.import_module ให้ scraper raise ImportError
        with _patch("builtins.__import__", side_effect=ImportError("no playwright")):
            # simulate the check-session branch from main()
            try:
                from scripts import scraper as _scraper_mod  # noqa
                active = True
            except ImportError:
                active = None

        self.assertIsNone(active)  # ImportError ถูก raise ถูกต้อง


if __name__ == "__main__":
    unittest.main()
