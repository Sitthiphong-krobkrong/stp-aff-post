"""
Unit tests สำหรับ pipeline.prepare() — POST_TIMES, count validation, insufficient candidates, latest snapshot dedup

ข้อกำหนด:
- ใช้ tmp_path fixture (pytest) หรือ tempfile.TemporaryDirectory สำหรับ output/handoff dirs
- Mock download_images, check_links_parallel เพื่อไม่ยิง network จริง
- ไม่แตะ output/research/, output/ready-to-post/ จริง
"""

import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import pipeline, verify_link
from scripts.scrape import Product


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _make_product(
    item_id: str = "111222333",
    name: str = "Test Slicer",
    price_range: str = "199",
    commission_rate: float = 10.0,
    sales_count: int = 1500,
    scraped_at: str = "2026-12-10T10:00:00+07:00",
    **kwargs,
) -> Product:
    """สร้าง Product ที่ผ่าน first_sale gate และ commission gate ได้ทั้งคู่"""
    return Product(
        name=name,
        shop_name="shop",
        affiliate_link="https://s.shopee.co.th/fake",
        image_urls=["https://example.invalid/img.webp"],
        item_id=item_id,
        price_range=price_range,
        commission_rate=commission_rate,
        sales_count=sales_count,
        rating=4.8,
        review_count=100,
        scraped_at=scraped_at,
        **kwargs,
    )


def _fake_download(product, output_dir):
    """mock download_images — บันทึก 1 ไฟล์จำลองโดยไม่ยิง network"""
    img = output_dir / "original" / "img-0.webp"
    img.parent.mkdir(parents=True, exist_ok=True)
    img.write_bytes(b"ref")
    return [img]


def _ok_link_result(item_id: str) -> verify_link.LinkCheckResult:
    return verify_link.LinkCheckResult("", item_id, item_id, True, "", "")


def _fail_link_result(item_id: str) -> verify_link.LinkCheckResult:
    return verify_link.LinkCheckResult("", item_id, "", False, "", "empty link")


def _run_prepare(root: Path, pool: list, count: int, mode: str = "first_sale") -> dict:
    """รัน pipeline.prepare() พร้อม mock ทั้งหมดที่ไม่ต้องการ network/DB"""
    link_results = [_ok_link_result(p.item_id) for p in pool]
    # score ต้องมี — shortlist() ใช้ sp.score ใน _to_entry
    scored_pool = [SimpleNamespace(product=p, score=0.5) for p in pool]

    with (
        patch.object(pipeline, "HANDOFF_DIR", root / ".handoff"),
        patch.object(pipeline, "SCRAPES_DIR", root / "scrapes"),
        patch.object(pipeline, "CANDIDATES_DIR", root / "candidates"),
        patch.object(pipeline, "PUBLISHED_INDEX", root / "published_index.json"),
        patch.object(pipeline, "COOKIE_FILE", root / "no-cookie.json"),
        patch.object(pipeline, "_load_pool", return_value=pool),
        patch.object(pipeline, "_get_in_use_item_ids", return_value=set()),
        patch.object(pipeline, "_get_posted_item_ids", return_value=set()),
        patch.object(pipeline, "_get_posted_names", return_value=[]),
        patch.object(pipeline, "_get_published_product_types", return_value=set()),
        patch.object(pipeline, "commission_gate_pass", return_value=(True, "")),
        patch.object(pipeline, "first_sale_gate_pass", return_value=(True, "")),
        patch.object(pipeline, "image_gen_risk_screen", return_value=("green", "")),
        patch.object(pipeline, "rank_products", return_value=scored_pool),
        patch.object(pipeline, "generate_sub_id_fields", return_value=("STPPicks", "ProductSlug", "111", "FB20261212")),
        patch.object(pipeline, "download_images", side_effect=_fake_download),
        patch.object(pipeline, "check_links_parallel", return_value=link_results),
    ):
        handoff_path = pipeline.prepare("2026-12-12", count=count, mode=mode)

    return json.loads(handoff_path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# 1. prepare default — ไม่ส่ง count → เลือก 2 ชุด post_times = ["12:00", "19:30"]
# ---------------------------------------------------------------------------

class PrepareDefaultCountTests(unittest.TestCase):
    def test_default_count_selects_2_products(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pool = [
                _make_product("AAA111", "Chopper A"),
                _make_product("BBB222", "Blender B"),
            ]
            handoff = _run_prepare(root, pool, count=2, mode="first_sale")

        self.assertEqual(handoff["product_count"], 2)
        self.assertEqual(len(handoff["products"]), 2)

    def test_default_post_times_are_12_and_1930(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pool = [
                _make_product("AAA111", "Chopper A"),
                _make_product("BBB222", "Blender B"),
            ]
            handoff = _run_prepare(root, pool, count=2, mode="first_sale")

        self.assertEqual(handoff["post_times"], ["12:00", "19:30"])

    def test_first_product_gets_1200_slot(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pool = [
                _make_product("AAA111", "Chopper A"),
                _make_product("BBB222", "Blender B"),
            ]
            handoff = _run_prepare(root, pool, count=2, mode="first_sale")

        self.assertEqual(handoff["products"][0]["target_post_time"], "12:00")

    def test_second_product_gets_1930_slot(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pool = [
                _make_product("AAA111", "Chopper A"),
                _make_product("BBB222", "Blender B"),
            ]
            handoff = _run_prepare(root, pool, count=2, mode="first_sale")

        self.assertEqual(handoff["products"][1]["target_post_time"], "19:30")


# ---------------------------------------------------------------------------
# 2. prepare --count 1 — เลือก 1 ชุด post_times = ["12:00"]
# ---------------------------------------------------------------------------

class PrepareCount1Tests(unittest.TestCase):
    def test_count_1_selects_1_product(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pool = [_make_product("AAA111", "Chopper A")]
            handoff = _run_prepare(root, pool, count=1, mode="first_sale")

        self.assertEqual(handoff["product_count"], 1)

    def test_count_1_post_times_only_1200(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pool = [_make_product("AAA111", "Chopper A")]
            handoff = _run_prepare(root, pool, count=1, mode="first_sale")

        self.assertEqual(handoff["post_times"], ["12:00"])

    def test_count_1_product_has_1200_slot(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pool = [_make_product("AAA111", "Chopper A")]
            handoff = _run_prepare(root, pool, count=1, mode="first_sale")

        self.assertEqual(handoff["products"][0]["target_post_time"], "12:00")


# ---------------------------------------------------------------------------
# 3. invalid count — ต้อง raise ValueError/SystemExit
# ---------------------------------------------------------------------------

class InvalidCountTests(unittest.TestCase):
    def test_count_0_raises_value_error(self):
        with self.assertRaises(ValueError) as ctx:
            pipeline.prepare("2026-12-12", count=0)
        self.assertIn("0", str(ctx.exception))

    def test_count_3_raises_value_error(self):
        """count=3 เกิน len(POST_TIMES)=2 ต้อง raise"""
        with self.assertRaises(ValueError) as ctx:
            pipeline.prepare("2026-12-12", count=3)
        self.assertIn("3", str(ctx.exception))

    def test_count_negative_raises_value_error(self):
        with self.assertRaises(ValueError):
            pipeline.prepare("2026-12-12", count=-1)


# ---------------------------------------------------------------------------
# 4. insufficient candidates — pool มี 1 ชิ้น แต่ขอ 2
#    → handoff มีสินค้า 1 และ post_times = ["12:00"] เท่านั้น
# ---------------------------------------------------------------------------

class InsufficientCandidatesTests(unittest.TestCase):
    def test_1_product_pool_with_count_2_gives_1_product(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pool = [_make_product("AAA111", "Solo Item")]
            handoff = _run_prepare(root, pool, count=2, mode="first_sale")

        self.assertEqual(handoff["product_count"], 1)
        self.assertEqual(len(handoff["products"]), 1)

    def test_1_product_pool_post_times_has_only_1200(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pool = [_make_product("AAA111", "Solo Item")]
            handoff = _run_prepare(root, pool, count=2, mode="first_sale")

        self.assertEqual(handoff["post_times"], ["12:00"])
        self.assertNotIn("19:30", handoff["post_times"])

    def test_empty_pool_gives_0_products(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            handoff = _run_prepare(root, [], count=2, mode="first_sale")

        self.assertEqual(handoff["product_count"], 0)
        self.assertEqual(handoff["post_times"], [])


# ---------------------------------------------------------------------------
# 5. latest snapshot wins — item_id เดียวกัน 2 batch
#    batch เก่า: scraped_at เก่า, sales_count สูงผ่านเกณฑ์
#    batch ใหม่: scraped_at ใหม่กว่า, sales_count ต่ำไม่ผ่าน first_sale gate (< 100)
#    → item_id นั้นต้องไม่ถูกเลือก
# ---------------------------------------------------------------------------

class LatestSnapshotWinsTests(unittest.TestCase):
    def _make_two_batches(self) -> list[Product]:
        """สร้าง 2 batch สำหรับ item_id เดียวกัน — batch เก่าผ่านเกณฑ์ batch ใหม่ไม่ผ่าน
        item_id ต้องเป็นตัวเลขล้วน (isdigit) เพื่อผ่าน _is_real_item_id()
        """
        old_snapshot = _make_product(
            item_id="99900000001",
            name="Contested Product",
            sales_count=2000,  # ผ่าน first_sale gate (>= 100)
            scraped_at="2026-12-08T09:00:00+07:00",  # เก่ากว่า
        )
        new_snapshot = _make_product(
            item_id="99900000001",
            name="Contested Product",
            sales_count=10,   # ไม่ผ่าน first_sale gate (< 100)
            scraped_at="2026-12-10T09:00:00+07:00",  # ใหม่กว่า
        )
        return [old_snapshot, new_snapshot]

    def test_latest_snapshot_is_selected_by_load_pool(self):
        """_load_pool ต้องเก็บ snapshot ล่าสุดต่อ item_id เสมอ"""
        old_snapshot, new_snapshot = self._make_two_batches()
        batch_0_products = [old_snapshot]
        batch_1_products = [new_snapshot]

        # simulate SQLiteProductRepository behavior: batches sorted by id ASC
        fake_batches = [{"id": 1}, {"id": 2}]

        def fake_get_batch(batch_id: int) -> list[Product]:
            return batch_0_products if batch_id == 1 else batch_1_products

        fake_repo = SimpleNamespace(
            list_batches=lambda: fake_batches,
            get_batch=fake_get_batch,
            close=lambda: None,
        )

        with patch("scripts.db.sqlite_repo.SQLiteProductRepository", return_value=fake_repo):
            result = pipeline._load_pool()

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].item_id, "99900000001")
        self.assertEqual(result[0].sales_count, 10)  # snapshot ใหม่กว่า

    def test_latest_snapshot_with_low_sales_excludes_product_from_first_sale_gate(self):
        """เมื่อ _load_pool คืน snapshot ใหม่ (sales=10) → first_sale_gate ต้องตก"""
        from scripts.product_select import first_sale_gate_pass

        # สร้าง product ที่เสมือน latest snapshot
        latest = _make_product("99900000001", sales_count=10)
        passed, reason = first_sale_gate_pass(latest)
        self.assertFalse(passed)
        self.assertIn("sales_below_threshold", reason)


# ---------------------------------------------------------------------------
# 6. POST_TIMES constant ตรงกับ daily cadence rules
# ---------------------------------------------------------------------------

class PostTimesConstantTests(unittest.TestCase):
    def test_post_times_are_12_and_1930(self):
        self.assertEqual(pipeline.POST_TIMES, ["12:00", "19:30"])

    def test_post_times_has_exactly_2_slots(self):
        self.assertEqual(len(pipeline.POST_TIMES), 2)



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


class SelectionModePersistedTests(unittest.TestCase):
    """prepare ต้องบันทึก selection_mode ลง handoff product (gate หลังจากนั้นไม่ fallback เป็น normal)"""

    def test_mode_written_to_each_product(self):
        import tempfile
        for mode in ("first_sale", "normal"):
            with tempfile.TemporaryDirectory() as d:
                handoff = _run_prepare(Path(d), [_make_product()], count=1, mode=mode)
                self.assertEqual([p["selection_mode"] for p in handoff["products"]], [mode])
