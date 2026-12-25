"""
Unit tests for First Sale Mode — first_sale_gate_pass() และ score_product_first_sale()
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.product_select import (
    FIRST_SALE_FILTERS,
    MIN_COMMISSION_THB,
    MIN_COMMISSION_THB_FIRST_SALE,
    first_sale_gate_pass,
    rank_products,
    score_product_first_sale,
)
from scripts.scrape import Product


def _product(
    price_range: str = "150",
    commission_rate: float | None = 8.0,
    rating: float | None = 4.9,
    review_count: int | None = 50,
    sales_count: int | None = 6000,
) -> Product:
    return Product(
        name="Test Product",
        shop_name="shop",
        affiliate_link="",
        image_urls=["http://img.example.com/1.jpg"],
        commission_rate=commission_rate,
        sales_count=sales_count,
        price_range=price_range,
        rating=rating,
        review_count=review_count,
    )


class FirstSaleConstantsTests(unittest.TestCase):
    def test_normal_commission_gate_unchanged(self):
        """Normal mode gate ต้องยังเป็น 10 THB (RULES.md)"""
        self.assertEqual(MIN_COMMISSION_THB, 10.0)

    def test_first_sale_commission_gate_is_5(self):
        self.assertEqual(MIN_COMMISSION_THB_FIRST_SALE, 5.0)

    def test_first_sale_price_range(self):
        self.assertEqual(FIRST_SALE_FILTERS["min_price"], 100.0)
        self.assertEqual(FIRST_SALE_FILTERS["max_price"], 400.0)

    def test_first_sale_min_rating(self):
        self.assertEqual(FIRST_SALE_FILTERS["min_rating"], 4.8)

    def test_first_sale_min_sales(self):
        self.assertEqual(FIRST_SALE_FILTERS["min_sales"], 5000)


class FirstSaleGateTests(unittest.TestCase):
    def test_valid_product_passes(self):
        p = _product("150", 8.0, 4.9, 50, 6000)
        passed, reason = first_sale_gate_pass(p)
        self.assertTrue(passed)
        self.assertEqual(reason, "")

    def test_price_below_min_fails(self):
        p = _product("99", 15.0, 4.9, 50, 6000)
        passed, reason = first_sale_gate_pass(p)
        self.assertFalse(passed)
        self.assertIn("price_below_first_sale_min", reason)

    def test_price_above_max_fails(self):
        p = _product("450", 8.0, 4.9, 50, 6000)
        passed, reason = first_sale_gate_pass(p)
        self.assertFalse(passed)
        self.assertIn("price_above_first_sale_max", reason)

    def test_commission_below_5_thb_fails(self):
        # 120 × 4% = 4.8 THB < 5
        p = _product("120", 4.0, 4.9, 50, 6000)
        passed, reason = first_sale_gate_pass(p)
        self.assertFalse(passed)
        self.assertIn("commission_below_first_sale_threshold", reason)

    def test_commission_exactly_5_thb_passes(self):
        # 100 × 5% = 5.0 THB >= 5
        p = _product("100", 5.0, 4.9, 50, 6000)
        passed, _reason = first_sale_gate_pass(p)
        self.assertTrue(passed)

    def test_missing_rating_fails(self):
        p = _product("150", 8.0, None, 50, 6000)
        passed, reason = first_sale_gate_pass(p)
        self.assertFalse(passed)
        self.assertEqual(reason, "rating_unknown")

    def test_rating_below_threshold_fails(self):
        p = _product("150", 8.0, 4.7, 50, 6000)
        passed, reason = first_sale_gate_pass(p)
        self.assertFalse(passed)
        self.assertIn("rating_below_threshold", reason)

    def test_rating_exactly_48_passes(self):
        p = _product("150", 8.0, 4.8, 50, 6000)
        passed, _reason = first_sale_gate_pass(p)
        self.assertTrue(passed)

    def test_missing_sales_count_fails(self):
        p = _product("150", 8.0, 4.9, 50, None)
        passed, reason = first_sale_gate_pass(p)
        self.assertFalse(passed)
        self.assertEqual(reason, "sales_count_unknown")

    def test_sales_below_5000_fails(self):
        p = _product("150", 8.0, 4.9, 50, 4999)
        passed, reason = first_sale_gate_pass(p)
        self.assertFalse(passed)
        self.assertIn("sales_below_threshold", reason)

    def test_sales_exactly_5000_passes(self):
        p = _product("150", 8.0, 4.9, 50, 5000)
        passed, _reason = first_sale_gate_pass(p)
        self.assertTrue(passed)

    def test_price_400_passes(self):
        p = _product("400", 8.0, 4.9, 50, 6000)
        passed, reason = first_sale_gate_pass(p)
        self.assertTrue(passed, reason)

    def test_missing_price_fails(self):
        p = _product("", 8.0, 4.8, 50, 1500)
        passed, reason = first_sale_gate_pass(p)
        self.assertFalse(passed)
        self.assertEqual(reason, "price_unknown")


class FirstSaleScoringTests(unittest.TestCase):
    def test_score_in_range(self):
        p = _product("99", 8.0, 4.8, 50, 1500)
        result = score_product_first_sale(p)
        self.assertGreaterEqual(result.score, 0)
        self.assertLessEqual(result.score, 100)

    def test_cheaper_product_scores_higher_price(self):
        cheap = _product("49", 8.0, 4.8, 50, 1500)
        expensive = _product("199", 8.0, 4.8, 50, 1500)
        self.assertGreater(
            score_product_first_sale(cheap).breakdown["price"],
            score_product_first_sale(expensive).breakdown["price"],
        )

    def test_higher_rating_scores_higher(self):
        good = _product("99", 8.0, 5.0, 50, 1500)
        ok = _product("99", 8.0, 4.7, 50, 1500)
        self.assertGreater(
            score_product_first_sale(good).breakdown["rating"],
            score_product_first_sale(ok).breakdown["rating"],
        )

    def test_more_sales_scores_higher(self):
        popular = _product("99", 8.0, 4.8, 50, 5000)
        new = _product("99", 8.0, 4.8, 50, 100)
        self.assertGreater(
            score_product_first_sale(popular).breakdown["sales"],
            score_product_first_sale(new).breakdown["sales"],
        )

    def test_breakdown_keys_present(self):
        p = _product()
        result = score_product_first_sale(p)
        self.assertSetEqual(set(result.breakdown.keys()), {"price", "rating", "sales", "commission"})


class RankProductsModeTests(unittest.TestCase):
    def test_first_sale_mode_uses_first_sale_scoring(self):
        products = [_product("99", 8.0, 4.8, 50, 1500), _product("150", 10.0, 4.9, 100, 2000)]
        results = rank_products(products, mode="first_sale")
        self.assertEqual(len(results), 2)
        # breakdown ต้องมี key ของ first sale scoring
        self.assertIn("price", results[0].breakdown)

    def test_normal_mode_uses_normal_scoring(self):
        products = [_product("99", 8.0, 4.8, 50, 1500)]
        results = rank_products(products, mode="normal")
        self.assertEqual(len(results), 1)
        # breakdown ต้องมี key ของ normal scoring
        self.assertIn("commission", results[0].breakdown)
        self.assertIn("freshness", results[0].breakdown)

    def test_default_mode_is_normal(self):
        products = [_product()]
        results = rank_products(products)
        self.assertIn("freshness", results[0].breakdown)

    def test_top_n_respected(self):
        products = [_product() for _ in range(5)]
        results = rank_products(products, mode="first_sale", top_n=3)
        self.assertEqual(len(results), 3)


class BackwardCompatibilityTests(unittest.TestCase):
    def test_product_without_rating_still_works_in_normal_mode(self):
        """Product ที่ไม่มี rating/review_count ต้องใช้ normal mode ได้ปกติ"""
        p = Product(
            name="Old Product",
            shop_name="shop",
            affiliate_link="",
            price_range="500",
            commission_rate=10.0,
            sales_count=1000,
        )
        results = rank_products([p], mode="normal")
        self.assertEqual(len(results), 1)

    def test_existing_data_compatible(self):
        """Product ที่ rating=None ต้อง fail first_sale_gate gracefully"""
        p = Product(
            name="Old Product",
            shop_name="shop",
            affiliate_link="",
            price_range="150",
            commission_rate=8.0,
            sales_count=6000,
            rating=None,
        )
        passed, reason = first_sale_gate_pass(p)
        self.assertFalse(passed)
        self.assertEqual(reason, "rating_unknown")


class ReviewCountScoringTests(unittest.TestCase):
    """Gap 1: review_count ต้องมีผลต่อ rating bucket (30%) ใน first_sale scoring"""

    def test_more_reviews_scores_higher_in_rating_bucket(self):
        few_reviews = _product("99", 8.0, 4.8, 10, 1500)
        many_reviews = _product("99", 8.0, 4.8, 500, 1500)
        self.assertGreater(
            score_product_first_sale(many_reviews).breakdown["rating"],
            score_product_first_sale(few_reviews).breakdown["rating"],
        )

    def test_zero_reviews_still_scores(self):
        p = _product("99", 8.0, 4.8, 0, 1500)
        result = score_product_first_sale(p)
        self.assertGreaterEqual(result.breakdown["rating"], 0)

    def test_none_review_count_treated_as_zero(self):
        p_none = _product("99", 8.0, 4.8, None, 500)
        p_zero = _product("99", 8.0, 4.8, 0, 1500)
        self.assertEqual(
            score_product_first_sale(p_none).breakdown["rating"],
            score_product_first_sale(p_zero).breakdown["rating"],
        )

    def test_rating_still_dominant_in_bucket(self):
        """rating 5.0 + 0 reviews ต้องได้ bucket score สูงกว่า rating 4.7 + 5000 reviews"""
        perfect_rating_no_reviews = _product("99", 8.0, 5.0, 0, 1500)
        low_rating_many_reviews = _product("99", 8.0, 4.7, 5000, 1500)
        self.assertGreater(
            score_product_first_sale(perfect_rating_no_reviews).breakdown["rating"],
            score_product_first_sale(low_rating_many_reviews).breakdown["rating"],
        )


class PipelineModeIntegrationTests(unittest.TestCase):
    """Gap 2: pipeline prepare() ต้องใช้ gate ที่ถูกต้องตาม mode"""

    def test_first_sale_gate_rejects_high_price(self):
        """สินค้าราคา >400 ต้องตก first_sale gate"""
        p = _product("500", 10.0, 4.8, 50, 1500)
        passed, reason = first_sale_gate_pass(p)
        self.assertFalse(passed)
        self.assertIn("price_above_first_sale_max", reason)

    def test_normal_commission_gate_allows_high_price(self):
        """สินค้าราคา 500 ฿ comm 10% = ฿50 ต้องผ่าน normal gate (>= ฿10)"""
        from scripts.product_select import commission_gate_pass
        p = _product("500", 10.0, 4.8, 50, 1500)
        passed, _ = commission_gate_pass(p)
        self.assertTrue(passed)

    def test_first_sale_gate_rejects_low_commission(self):
        """comm 4% × ฿120 = ฿4.8 < ฿5 ต้องตก first_sale gate"""
        p = _product("120", 4.0, 4.9, 50, 6000)
        passed, reason = first_sale_gate_pass(p)
        self.assertFalse(passed)
        self.assertIn("commission_below_first_sale_threshold", reason)

    def test_rank_products_first_sale_excludes_ineligible_via_gate(self):
        """rank_products ใน first_sale mode ต้องไม่ return สินค้าราคา >400 ถ้าผ่าน gate ก่อน rank"""
        eligible = _product("150", 8.0, 4.9, 50, 6000)
        ineligible = _product("500", 10.0, 4.8, 50, 1500)
        # pre-filter ด้วย first_sale_gate_pass ก่อน rank_products (เหมือนที่ pipeline ทำ)
        candidates = [p for p in [eligible, ineligible] if first_sale_gate_pass(p)[0]]
        results = rank_products(candidates, mode="first_sale")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].product, eligible)


if __name__ == "__main__":
    unittest.main()
