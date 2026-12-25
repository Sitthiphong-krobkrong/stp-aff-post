"""
Unit tests for T04 — Commission filter in select.py
ตรวจ commission_gate_pass() และ _parse_min_price()
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.product_select import (
    MIN_COMMISSION_THB,
    _parse_min_price,
    commission_gate_pass,
)
from scripts.scrape import Product


def _product(price_range: str, commission_rate: float | None) -> Product:
    return Product(
        name="Test Product",
        shop_name="shop",
        affiliate_link="",
        image_urls=[],
        commission_rate=commission_rate,
        price_range=price_range,
    )


class ParseMinPriceTests(unittest.TestCase):
    def test_range_string_returns_minimum(self):
        self.assertEqual(_parse_min_price("100-200"), 100.0)

    def test_single_price_string(self):
        self.assertEqual(_parse_min_price("150"), 150.0)

    def test_thai_baht_format(self):
        self.assertEqual(_parse_min_price("฿120 - ฿300"), 120.0)

    def test_comma_separator(self):
        self.assertEqual(_parse_min_price("1,200-2,500"), 1200.0)

    def test_empty_string_returns_none(self):
        self.assertIsNone(_parse_min_price(""))

    def test_no_numbers_returns_none(self):
        self.assertIsNone(_parse_min_price("N/A"))


class CommissionGateTests(unittest.TestCase):
    """ตรวจ commission_gate_pass() ตาม acceptance: ≥ ฿10 ผ่าน, < ฿10 ไม่ผ่าน"""

    def test_above_threshold_passes(self):
        """200 THB × 15% = 30 THB → pass"""
        p = _product("200-400", 15.0)
        passed, reason = commission_gate_pass(p)
        self.assertTrue(passed)
        self.assertEqual(reason, "")

    def test_exactly_threshold_passes(self):
        """100 THB × 10% = 10 THB → ผ่านพอดี (>= 10)"""
        p = _product("100", 10.0)
        passed, _reason = commission_gate_pass(p)
        self.assertTrue(passed)

    def test_below_threshold_fails(self):
        """95 THB × 10% = 9.5 THB → ไม่ผ่าน"""
        p = _product("95-200", 10.0)
        passed, reason = commission_gate_pass(p)
        self.assertFalse(passed)
        self.assertIn("commission_below_threshold", reason)

    def test_missing_commission_rate_fails(self):
        """commission_rate ไม่มี → ไม่ผ่าน commission_rate_unknown"""
        p = _product("500-1000", None)
        passed, reason = commission_gate_pass(p)
        self.assertFalse(passed)
        self.assertEqual(reason, "commission_rate_unknown")

    def test_missing_price_range_fails(self):
        """price_range ว่าง → ไม่ผ่าน price_unknown"""
        p = _product("", 10.0)
        passed, reason = commission_gate_pass(p)
        self.assertFalse(passed)
        self.assertEqual(reason, "price_unknown")

    def test_unparseable_price_fails(self):
        """price_range ไม่มีตัวเลข → ไม่ถูกเลือกอัตโนมัติ"""
        p = _product("N/A", 15.0)
        passed, reason = commission_gate_pass(p)
        self.assertFalse(passed)
        self.assertEqual(reason, "price_unknown")

    def test_uses_min_price_for_conservative_estimate(self):
        """ใช้ราคาต่ำสุด เพื่อ conservative estimate — 90 THB × 10% = 9 THB → ไม่ผ่าน"""
        p = _product("90-500", 10.0)  # max price 500 × 10% = 50 → would pass, but min 90 × 10% = 9
        passed, reason = commission_gate_pass(p)
        self.assertFalse(passed)
        self.assertIn("commission_below_threshold", reason)

    def test_min_commission_constant_is_10(self):
        """Normal mode gate = ฿10 ตาม RULES.md (ลดจาก ฿20 ใน a18a73d)"""
        self.assertEqual(MIN_COMMISSION_THB, 10.0)


if __name__ == "__main__":
    unittest.main()
