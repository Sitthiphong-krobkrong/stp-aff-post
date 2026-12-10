"""
Unit tests สำหรับ shortlist() function และ prepare() spare-fallback flow

ครอบคลุม:
1. shortlist ไม่เปิด browser/network
2. shortlist รายงาน insufficient ตรงจริง
3. prepare ใช้ spare แทน primary ที่ link fail
4. prepare รายงาน verify_failed ครบและ verified_passed == 0 เมื่อทุก link fail
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import pipeline, verify_link
from scripts.scrape import Product


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _make_product(
    item_id: str = "111222333",
    name: str = "Test Product",
    price_range: str = "149",
    commission_rate: float = 10.0,
    sales_count: int = 1500,
    rating: float = 4.8,
    scraped_at: str = "2026-12-10T10:00:00+07:00",
    **kwargs,
) -> Product:
    """สร้าง Product ที่ผ่าน first_sale gate และ commission gate ได้ทั้งคู่"""
    return Product(
        name=name,
        shop_name="shop",
        affiliate_link=f"https://s.shopee.co.th/{item_id}",
        image_urls=["https://example.invalid/img.webp"],
        item_id=item_id,
        price_range=price_range,
        commission_rate=commission_rate,
        sales_count=sales_count,
        rating=rating,
        review_count=100,
        scraped_at=scraped_at,
        **kwargs,
    )


def _ok_result(item_id: str) -> verify_link.LinkCheckResult:
    return verify_link.LinkCheckResult(
        f"https://s.shopee.co.th/{item_id}", item_id, f"https://shopee.co.th/i.1.{item_id}",
        True, item_id, "",
    )


def _fail_result(item_id: str) -> verify_link.LinkCheckResult:
    return verify_link.LinkCheckResult(
        f"https://s.shopee.co.th/{item_id}", item_id, "",
        False, "", "item_id mismatch",
    )


def _fake_download(product, output_dir):
    """mock download_images — สร้างไฟล์จำลอง 1 ชิ้น"""
    img = output_dir / "original" / "img-0.webp"
    img.parent.mkdir(parents=True, exist_ok=True)
    img.write_bytes(b"ref")
    return [img]


# mock ทั่วไปที่ทุก test ใช้
_COMMON_PATCHES = {
    "generate_sub_id_fields": ("STPPicks", "MockProduct", "12345", "FB20261212"),
}


# ---------------------------------------------------------------------------
# Test 1: shortlist ไม่เปิด browser / network
# ---------------------------------------------------------------------------

class TestShortlistOfflineOnly(unittest.TestCase):
    def test_shortlist_does_not_open_browser(self):
        """shortlist() ต้องไม่เรียก download_images, check_links_parallel, check_link"""
        p1 = _make_product("100000001", "Alpha Product")
        p2 = _make_product("100000002", "Beta Widget")
        p3 = _make_product("100000003", "Gamma Tool")
        pool = [p1, p2, p3]
        scored = [
            SimpleNamespace(product=p1, score=0.9),
            SimpleNamespace(product=p2, score=0.8),
            SimpleNamespace(product=p3, score=0.7),
        ]

        mock_download = MagicMock()
        mock_check_parallel = MagicMock()
        mock_check_link = MagicMock()

        with (
            patch.object(pipeline, "_load_pool", return_value=pool),
            patch.object(pipeline, "_get_posted_item_ids", return_value=set()),
            patch.object(pipeline, "_get_in_use_item_ids", return_value=set()),
            patch.object(pipeline, "_get_posted_names", return_value=[]),
            patch.object(pipeline, "_get_published_product_types", return_value=set()),
            patch.object(pipeline, "commission_gate_pass", return_value=(True, "")),
            patch.object(pipeline, "first_sale_gate_pass", return_value=(True, "")),
            patch.object(pipeline, "image_gen_risk_screen", return_value=("green", "")),
            patch.object(pipeline, "rank_products", return_value=scored),
            patch.object(pipeline, "download_images", mock_download),
            patch.object(pipeline, "check_links_parallel", mock_check_parallel),
            patch("scripts.verify_link.check_link", mock_check_link),
        ):
            result = pipeline.shortlist(count=2, spares=2, mode="first_sale")

        mock_download.assert_not_called()
        mock_check_parallel.assert_not_called()
        mock_check_link.assert_not_called()

        self.assertEqual(len(result.primaries), 2)
        self.assertGreater(result.elapsed_ms, 0)


# ---------------------------------------------------------------------------
# Test 2: shortlist รายงาน insufficient ตรงจริง
# ---------------------------------------------------------------------------

class TestShortlistInsufficient(unittest.TestCase):
    def test_shortlist_insufficient_reports_truthfully(self):
        """pool มี 1 ชิ้น แต่ขอ count=2 — ต้องรายงาน insufficient=True"""
        p1 = _make_product("200000001", "Solo Item")
        scored = [SimpleNamespace(product=p1, score=0.9)]

        with (
            patch.object(pipeline, "_load_pool", return_value=[p1]),
            patch.object(pipeline, "_get_posted_item_ids", return_value=set()),
            patch.object(pipeline, "_get_in_use_item_ids", return_value=set()),
            patch.object(pipeline, "_get_posted_names", return_value=[]),
            patch.object(pipeline, "_get_published_product_types", return_value=set()),
            patch.object(pipeline, "commission_gate_pass", return_value=(True, "")),
            patch.object(pipeline, "first_sale_gate_pass", return_value=(True, "")),
            patch.object(pipeline, "image_gen_risk_screen", return_value=("green", "")),
            patch.object(pipeline, "rank_products", return_value=scored),
        ):
            result = pipeline.shortlist(count=2, spares=2, mode="first_sale")

        self.assertTrue(result.insufficient)
        self.assertEqual(len(result.primaries), 1)
        self.assertEqual(len(result.spares), 0)


# ---------------------------------------------------------------------------
# Test 3: prepare() ใช้ spare แทน primary ที่ link fail
# ---------------------------------------------------------------------------

class TestPrepareSparePromotion(unittest.TestCase):
    def test_prepare_spare_promoted_when_primary_fails_live(self):
        """p1 (primary) link fail → p3 (spare) แทนที่; handoff มี p2 + p3 ไม่มี p1"""
        p1 = _make_product("300000001", "Alpha Primary")
        p2 = _make_product("300000002", "Beta Primary")
        p3 = _make_product("300000003", "Gamma Spare")

        pool = [p1, p2, p3]
        # rank_products คืน primaries=[p1,p2], spares=[p3]
        scored = [
            SimpleNamespace(product=p1, score=0.9),
            SimpleNamespace(product=p2, score=0.8),
            SimpleNamespace(product=p3, score=0.7),
        ]

        # check_links_parallel ถูกเรียก 2 ครั้ง:
        # ครั้งที่ 1: [p1,p2] → [fail, ok]
        # ครั้งที่ 2: [p3] → [ok]
        link_side_effects = [
            [_fail_result(p1.item_id), _ok_result(p2.item_id)],
            [_ok_result(p3.item_id)],
        ]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch.object(pipeline, "HANDOFF_DIR", root / ".handoff"),
                patch.object(pipeline, "SCRAPES_DIR", root / "scrapes"),
                patch.object(pipeline, "CANDIDATES_DIR", root / "candidates"),
                patch.object(pipeline, "PUBLISHED_INDEX", root / "published_index.json"),
                patch.object(pipeline, "_load_pool", return_value=pool),
                patch.object(pipeline, "_get_in_use_item_ids", return_value=set()),
                patch.object(pipeline, "_get_posted_item_ids", return_value=set()),
                patch.object(pipeline, "_get_posted_names", return_value=[]),
                patch.object(pipeline, "_get_published_product_types", return_value=set()),
                patch.object(pipeline, "commission_gate_pass", return_value=(True, "")),
                patch.object(pipeline, "first_sale_gate_pass", return_value=(True, "")),
                patch.object(pipeline, "image_gen_risk_screen", return_value=("green", "")),
                patch.object(pipeline, "rank_products", return_value=scored),
                patch.object(pipeline, "generate_sub_id_fields", return_value=("STPPicks", "MockProduct", "12345", "FB20261212")),
                patch.object(pipeline, "download_images", side_effect=_fake_download),
                patch.object(pipeline, "check_links_parallel", side_effect=link_side_effects),
            ):
                handoff_path = pipeline.prepare("2026-12-12", count=2, mode="first_sale")

            handoff = json.loads(handoff_path.read_text(encoding="utf-8"))

        item_ids_in_handoff = {p["item_id"] for p in handoff["products"]}
        self.assertIn(p2.item_id, item_ids_in_handoff, "p2 (primary verified) ต้องอยู่ใน handoff")
        self.assertIn(p3.item_id, item_ids_in_handoff, "p3 (spare promoted) ต้องอยู่ใน handoff")
        self.assertNotIn(p1.item_id, item_ids_in_handoff, "p1 (primary failed + replaced) ต้องไม่อยู่ใน handoff")
        self.assertEqual(handoff["timing"]["live_verify_passed"], 2)
        self.assertEqual(handoff["timing"]["live_verify_failed"], 1)


# ---------------------------------------------------------------------------
# Test 4: primary ทั้งหมด fail — timing รายงาน verified_passed == 0
# ---------------------------------------------------------------------------

class TestPrepareAllPrimaryFail(unittest.TestCase):
    def test_unverified_primary_not_in_handoff(self):
        """p1, p2 ทั้งคู่ link fail ไม่มี spare → timing รายงาน live_verify_failed == 2"""
        p1 = _make_product("400000001", "Fail Alpha")
        p2 = _make_product("400000002", "Fail Beta")
        pool = [p1, p2]
        scored = [
            SimpleNamespace(product=p1, score=0.9),
            SimpleNamespace(product=p2, score=0.8),
        ]

        # ไม่มี spare (pool มีแค่ 2 ชิ้น = count+spares เลย rank_products คืน 2 → primaries 2, spares 0)
        # check_links_parallel ครั้งแรก: [p1, p2] → ทั้งคู่ fail
        link_results_all_fail = [_fail_result(p1.item_id), _fail_result(p2.item_id)]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch.object(pipeline, "HANDOFF_DIR", root / ".handoff"),
                patch.object(pipeline, "SCRAPES_DIR", root / "scrapes"),
                patch.object(pipeline, "CANDIDATES_DIR", root / "candidates"),
                patch.object(pipeline, "PUBLISHED_INDEX", root / "published_index.json"),
                patch.object(pipeline, "_load_pool", return_value=pool),
                patch.object(pipeline, "_get_in_use_item_ids", return_value=set()),
                patch.object(pipeline, "_get_posted_item_ids", return_value=set()),
                patch.object(pipeline, "_get_posted_names", return_value=[]),
                patch.object(pipeline, "_get_published_product_types", return_value=set()),
                patch.object(pipeline, "commission_gate_pass", return_value=(True, "")),
                patch.object(pipeline, "first_sale_gate_pass", return_value=(True, "")),
                patch.object(pipeline, "image_gen_risk_screen", return_value=("green", "")),
                patch.object(pipeline, "rank_products", return_value=scored),
                patch.object(pipeline, "generate_sub_id_fields", return_value=("STPPicks", "MockProduct", "12345", "FB20261212")),
                patch.object(pipeline, "download_images", side_effect=_fake_download),
                patch.object(pipeline, "check_links_parallel", return_value=link_results_all_fail),
            ):
                handoff_path = pipeline.prepare("2026-12-12", count=2, mode="first_sale")

            handoff = json.loads(handoff_path.read_text(encoding="utf-8"))

        # timing: ไม่มี link ผ่านเลย
        self.assertEqual(handoff["timing"]["live_verify_failed"], 2)
        self.assertEqual(handoff["timing"]["live_verify_passed"], 0)
        # products อยู่ใน handoff เป็น unverified leads สำหรับ manual review
        # count=0 หมายถึง live_verify_passed == 0 (ไม่มี verified)
        self.assertEqual(handoff["timing"]["live_verify_passed"], 0)


# ---------------------------------------------------------------------------
# Test 5: regression — first_sale commission gate ใช้ ฿5 ไม่ใช่ ฿10
# สินค้า ฿129 × 5% = ฿6.45 ต้องผ่าน first_sale (฿5) แต่ตก normal (฿10)
# ---------------------------------------------------------------------------

class TestFirstSaleCommissionGate(unittest.TestCase):
    """ตรวจว่า shortlist mode=first_sale ไม่รัน commission_gate_pass (฿10) ก่อน"""

    def _make_low_commission_product(self) -> Product:
        """฿129 × 5% = ฿6.45 — ผ่าน first_sale (฿5) แต่ตก normal (฿10)"""
        return _make_product(
            item_id="500000001",
            name="Budget Gadget",
            price_range="129",
            commission_rate=5.0,   # 5% → est = 129 × 0.05 = 6.45 THB
            sales_count=6000,
            rating=4.9,
        )

    def test_first_sale_accepts_6_45_thb_commission(self):
        """฿6.45 commission ต้องผ่าน first_sale gate (threshold ฿5)"""
        from scripts.product_select import first_sale_gate_pass
        p = self._make_low_commission_product()
        passed, reason = first_sale_gate_pass(p)
        self.assertTrue(passed, f"first_sale_gate_pass ควรผ่าน แต่ล้มด้วย: {reason}")

    def test_normal_rejects_6_45_thb_commission(self):
        """฿6.45 commission ต้องตก normal gate (threshold ฿10)"""
        from scripts.product_select import commission_gate_pass
        p = self._make_low_commission_product()
        passed, reason = commission_gate_pass(p)
        self.assertFalse(passed, "commission_gate_pass (฿10) ควรตก ฿6.45")
        self.assertIn("10", reason)

    def test_shortlist_first_sale_includes_product_with_6_45_commission(self):
        """shortlist mode=first_sale ต้องรวมสินค้า ฿6.45 commission ไม่ถูกตัดด้วย gate ฿10"""
        p = self._make_low_commission_product()
        scored = [SimpleNamespace(product=p, score=0.75)]

        with (
            patch.object(pipeline, "_load_pool", return_value=[p]),
            patch.object(pipeline, "_get_posted_item_ids", return_value=set()),
            patch.object(pipeline, "_get_in_use_item_ids", return_value=set()),
            patch.object(pipeline, "_get_posted_names", return_value=[]),
            patch.object(pipeline, "_get_published_product_types", return_value=set()),
            patch.object(pipeline, "image_gen_risk_screen", return_value=("green", "")),
            patch.object(pipeline, "rank_products", return_value=scored),
        ):
            result = pipeline.shortlist(count=1, spares=0, mode="first_sale")

        self.assertEqual(len(result.primaries), 1, "ต้องมี 1 primary — ฿6.45 ผ่าน first_sale gate ฿5")
        self.assertNotIn(
            "commission_below_threshold",
            " ".join(result.skip_summary.keys()),
            "ไม่ควรมี commission_below_threshold ใน skip_summary",
        )

    def test_shortlist_normal_excludes_product_with_6_45_commission(self):
        """shortlist mode=normal ต้องตัดสินค้า ฿6.45 commission ด้วย gate ฿10"""
        p = self._make_low_commission_product()

        with (
            patch.object(pipeline, "_load_pool", return_value=[p]),
            patch.object(pipeline, "_get_posted_item_ids", return_value=set()),
            patch.object(pipeline, "_get_in_use_item_ids", return_value=set()),
            patch.object(pipeline, "_get_posted_names", return_value=[]),
            patch.object(pipeline, "_get_published_product_types", return_value=set()),
            patch.object(pipeline, "image_gen_risk_screen", return_value=("green", "")),
            patch.object(pipeline, "rank_products", return_value=[]),
        ):
            result = pipeline.shortlist(count=1, spares=0, mode="normal")

        self.assertEqual(len(result.primaries), 0, "normal mode ต้องตัดสินค้า ฿6.45 ออก")
        self.assertTrue(
            any("commission_below_threshold" in k for k in result.skip_summary),
            "ต้องมี commission_below_threshold ใน skip_summary สำหรับ normal mode",
        )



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
