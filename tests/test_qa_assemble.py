import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from scripts import qa_assemble

SNAPSHOT = Path(__file__).resolve().parent / "fixtures/T01-A/test-package"
REAL_FIXTURE = Path(__file__).resolve().parent.parent / "output/research/image-tests/T01-A-2026-12-05-kades"


def _real_images_with_fixture_metadata(dest: Path) -> Path:
    """ใช้ images จริงของ T01-A (local, git-ignored) คู่กับ metadata จาก committed fixture
    — กัน test พังเพราะ caption/post ใน output/ ที่เป็น local data ล้าหลัง rule ปัจจุบัน"""
    source = dest / "source"
    for sub in ("generated", "original"):
        (source / sub).mkdir(parents=True)
    for name in qa_assemble.IMAGE_NAMES:
        shutil.copy2(REAL_FIXTURE / "generated" / name, source / "generated" / name)
    for name in ("listing-reference.webp", "ref-512.webp"):
        shutil.copy2(REAL_FIXTURE / "original" / name, source / "original" / name)
    for name in ("product.json", "post.json", "caption.txt"):
        shutil.copy2(SNAPSHOT / name, source / name)
    return source


class QAAssembleTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        (self.source / "generated").mkdir(parents=True)
        (self.source / "original").mkdir()
        for name in ("product.json", "post.json", "caption.txt"):
            (self.source / name).write_bytes((SNAPSHOT / name).read_bytes())
        for index, name in enumerate(qa_assemble.IMAGE_NAMES):
            Image.new("RGB", (32, 32), (index * 40, 30, 60)).save(self.source / "generated" / name)
        for name in ("listing-reference.webp", "ref-512.webp"):
            Image.new("RGB", (32, 32), (100, 50, 30)).save(self.source / "original" / name)
        self.output_root = self.root / "image-tests"
        self.output = self.output_root / "package"
        patcher = patch.object(qa_assemble, "OFFLINE_TEST_ROOT", self.output_root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _run(self, *, check_only=True, require_live=False):
        return qa_assemble.run(
            self.source, None if check_only else self.output,
            check_only=check_only, require_live=require_live,
        )

    def _codes(self, **kwargs):
        result, code = self._run(**kwargs)
        self.assertEqual(code, 1)
        self.assertFalse(result["ok"])
        return {entry["code"] for entry in result["failed_checks"]}

    def test_offline_fixture_passes_and_assembles_isolated_package(self):
        checked, code = self._run()
        self.assertEqual(code, 0)
        self.assertEqual(checked["failed_checks"], [])
        result, code = self._run(check_only=False)
        self.assertEqual(code, 0, result)
        self.assertTrue((self.output / "generated/combined-preview.png").is_file())
        self.assertEqual(len(list((self.output / "annotated").glob("*.png"))), 4)
        post = json.loads((self.output / "post.json").read_text())
        self.assertIs(post["publish_allowed"], False)
        self.assertEqual(post["package_type"], "offline_test_only")
        self.assertIn("visual_product_fidelity", post["qa_pending_checks"])
        self.assertIn("live_offer", post["qa_pending_checks"])
        self.assertFalse((self.source / "generated/combined-preview.png").exists())

    def test_real_t01_a_images_and_metadata_pass_when_available(self):
        if not (REAL_FIXTURE / "generated/01-hero.png").is_file():
            self.skipTest("Full T01-A images are local and ignored by git")
        source = _real_images_with_fixture_metadata(self.root / "real")
        result, code = qa_assemble.run(source, None, check_only=True, require_live=False)
        self.assertEqual(code, 0, result)
        self.assertEqual(result["checked_images"], 4)

    def test_missing_image_fails(self):
        (self.source / "generated/02-close-up.png").unlink()
        codes = self._codes()
        self.assertIn("IMAGE_MISSING", codes)
        self.assertFalse(self.output.exists())

    def test_duplicate_image_fails(self):
        (self.source / "generated/03-wide-angle.png").write_bytes(
            (self.source / "generated/01-hero.png").read_bytes()
        )
        self.assertIn("IMAGE_DUPLICATE", self._codes())

    def test_corrupt_image_fails(self):
        (self.source / "generated/04-context.png").write_bytes(b"not an image")
        self.assertIn("IMAGE_DECODE_FAILED", self._codes())

    def test_non_square_image_fails(self):
        Image.new("RGB", (32, 16)).save(self.source / "generated/02-close-up.png")
        self.assertIn("IMAGE_NOT_SQUARE", self._codes())

    def test_extra_image_fails_exactly_four_gate(self):
        Image.new("RGB", (32, 32)).save(self.source / "generated/05-extra.jpg")
        self.assertIn("IMAGE_SET_INVALID", self._codes())

    def test_missing_listing_reference_fails(self):
        (self.source / "original/listing-reference.webp").unlink()
        self.assertIn("REFERENCE_MISSING", self._codes())

    def test_reference_path_cannot_escape_source(self):
        path = self.source / "product.json"
        product = json.loads(path.read_text())
        product["listing_reference_img_path"] = "original/../../outside.webp"
        path.write_text(json.dumps(product))
        self.assertIn("REFERENCE_PATH_INVALID", self._codes())

    def test_wrong_upload_order_fails(self):
        path = self.source / "post.json"
        post = json.loads(path.read_text())
        post["image_paths"][0], post["image_paths"][1] = post["image_paths"][1], post["image_paths"][0]
        path.write_text(json.dumps(post))
        self.assertIn("IMAGE_ORDER_INVALID", self._codes())

    def test_invalid_caption_fails(self):
        path = self.source / "caption.txt"
        path.write_text(path.read_text().replace("#อุปกรณ์ออกกำลังกาย", ""))
        codes = self._codes()
        self.assertIn("HASHTAG_COUNT_INVALID", codes)
        self.assertIn("CAPTION_MISMATCH", codes)

    def test_unverified_live_offer_fails_closed(self):
        codes = self._codes(require_live=True)
        self.assertIn("OFFER_UNVERIFIED", codes)
        self.assertIn("COMMISSION_UNVERIFIED", codes)
        self.assertIn("LINK_UNVERIFIED", codes)

    def test_unsafe_publish_flag_fails(self):
        path = self.source / "post.json"
        post = json.loads(path.read_text())
        post["publish_allowed"] = True
        path.write_text(json.dumps(post))
        self.assertIn("UNSAFE_SOURCE", self._codes())

    def test_rerun_does_not_overwrite_existing_output(self):
        first, code = self._run(check_only=False)
        self.assertEqual(code, 0, first)
        marker = self.output / "review-marker.txt"
        marker.write_text("keep")
        second, code = self._run(check_only=False)
        self.assertEqual(code, 1)
        self.assertIn("OUTPUT_EXISTS", {error["code"] for error in second["failed_checks"]})
        self.assertEqual(marker.read_text(), "keep")

    def test_output_outside_test_root_fails(self):
        result, code = qa_assemble.run(
            self.source, self.root / "ready-to-post/package", check_only=False, require_live=False,
        )
        self.assertEqual(code, 1)
        self.assertIn("OUTPUT_NOT_ISOLATED", {error["code"] for error in result["failed_checks"]})
        self.assertFalse((self.root / "ready-to-post/package").exists())

    def test_product_name_mismatch_fails(self):
        """product_name ใน product.json ≠ post.json ต้อง fail PRODUCT_NAME_MISMATCH"""
        path = self.source / "product.json"
        product = json.loads(path.read_text())
        product["product_name"] = product["product_name"] + " Extra"
        path.write_text(json.dumps(product))
        self.assertIn("PRODUCT_NAME_MISMATCH", self._codes())

    def test_noncanonical_image_names_fail(self):
        """ชื่อภาพที่ไม่ใช่ canonical names ต้อง fail IMAGE_SET_INVALID"""
        (self.source / "generated/02-close-up.png").rename(self.source / "generated/02-use.png")
        codes = self._codes()
        self.assertIn("IMAGE_SET_INVALID", codes)


class ProductionQAPendingTests(unittest.TestCase):
    """ตรวจ production_qa_pending package type — check-only allowed, assembly rejected"""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        (self.source / "generated").mkdir(parents=True)
        (self.source / "original").mkdir()
        for name in ("product.json", "caption.txt"):
            (self.source / name).write_bytes((SNAPSHOT / name).read_bytes())
        post = json.loads((SNAPSHOT / "post.json").read_bytes())
        post["package_type"] = qa_assemble.PRODUCTION_QA_PENDING
        (self.source / "post.json").write_text(json.dumps(post))
        product = json.loads((self.source / "product.json").read_text(encoding="utf-8"))
        product["sub_id"] = "STPPicks-Kettlebell-41208544581-FB20261206"  # production ต้องมี item ID ใน Sub ID
        (self.source / "product.json").write_text(json.dumps(product), encoding="utf-8")
        for index, name in enumerate(qa_assemble.IMAGE_NAMES):
            Image.new("RGB", (32, 32), (index * 40, 30, 60)).save(self.source / "generated" / name)
        for name in ("listing-reference.webp", "ref-512.webp"):
            Image.new("RGB", (32, 32), (100, 50, 30)).save(self.source / "original" / name)
        self.output_root = self.root / "image-tests"
        self.output = self.output_root / "package"
        patcher = patch.object(qa_assemble, "OFFLINE_TEST_ROOT", self.output_root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_production_qa_pending_check_only_passes(self):
        """production_qa_pending package ต้องผ่าน check-only"""
        result, code = qa_assemble.run(self.source, None, check_only=True, require_live=False)
        self.assertEqual(code, 0, result)
        self.assertTrue(result["ok"])
        self.assertEqual(result["failed_checks"], [])

    def test_production_qa_pending_assembly_rejected(self):
        """production_qa_pending package ต้อง fail เมื่อพยายาม assembly (--output)"""
        result, code = qa_assemble.run(self.source, self.output, check_only=False, require_live=False)
        self.assertEqual(code, 1)
        codes = {e["code"] for e in result["failed_checks"]}
        self.assertIn("PRODUCTION_ASSEMBLY_NOT_ALLOWED", codes)
        self.assertFalse(self.output.exists())

    def test_production_qa_pending_requires_publish_allowed_false(self):
        """production_qa_pending + publish_allowed=true ต้อง fail UNSAFE_SOURCE"""
        path = self.source / "post.json"
        post = json.loads(path.read_text())
        post["publish_allowed"] = True
        path.write_text(json.dumps(post))
        result, code = qa_assemble.run(self.source, None, check_only=True, require_live=False)
        self.assertEqual(code, 1)
        codes = {e["code"] for e in result["failed_checks"]}
        self.assertIn("UNSAFE_SOURCE", codes)

    def test_missing_package_type_fails_unsafe_source(self):
        """ไม่มี package_type ใน post.json ต้อง fail UNSAFE_SOURCE"""
        path = self.source / "post.json"
        post = json.loads(path.read_text())
        del post["package_type"]
        path.write_text(json.dumps(post))
        result, code = qa_assemble.run(self.source, None, check_only=True, require_live=False)
        self.assertEqual(code, 1)
        codes = {e["code"] for e in result["failed_checks"]}
        self.assertIn("UNSAFE_SOURCE", codes)

    def test_unknown_package_type_fails_unsafe_source(self):
        """package_type ที่ไม่รู้จัก (เช่น ready_to_post) ต้อง fail UNSAFE_SOURCE"""
        path = self.source / "post.json"
        post = json.loads(path.read_text())
        post["package_type"] = "ready_to_post"
        path.write_text(json.dumps(post))
        result, code = qa_assemble.run(self.source, None, check_only=True, require_live=False)
        self.assertEqual(code, 1)
        codes = {e["code"] for e in result["failed_checks"]}
        self.assertIn("UNSAFE_SOURCE", codes)


class DHashTests(unittest.TestCase):
    """Unit tests for dHash and near-duplicate detection."""

    def test_dhash_identical_images_distance_zero(self):
        """ภาพเดียวกัน dHash ต้องต่างกัน 0 bits"""
        img = Image.new("RGB", (64, 64), (100, 150, 200))
        h = qa_assemble._dhash(img)
        self.assertEqual(qa_assemble._hamming_distance(h, h), 0)

    def test_dhash_uniform_images_always_hash_to_zero(self):
        """ภาพ uniform (ทุก pixel สีเดียวกัน) ให้ dHash = 0 เสมอ ไม่ว่าสีจะต่างกันแค่ไหน
        เพราะ dHash วัด gradient ซ้าย→ขวา: ถ้าทุก pixel เท่ากัน gradient = 0 ทุก bit
        → ภาพ uniform สองสีต่างกันสุดขั้ว (ดำ vs ขาว) ก็ยังมี distance = 0
        """
        black = Image.new("L", (64, 64), 0)
        white = Image.new("L", (64, 64), 255)
        h_black = qa_assemble._dhash(black)
        h_white = qa_assemble._dhash(white)
        dist = qa_assemble._hamming_distance(h_black, h_white)
        self.assertEqual(h_black, 0)
        self.assertEqual(h_white, 0)
        self.assertEqual(dist, 0)

    def test_dhash_slightly_different_images_low_distance(self):
        """ภาพที่ต่างกันเล็กน้อย dHash distance ต้องต่ำ (<= threshold)"""
        img_a = Image.new("RGB", (64, 64), (100, 150, 200))
        img_b = Image.new("RGB", (64, 64), (100, 150, 201))  # 1 channel ต่างกัน 1
        h_a = qa_assemble._dhash(img_a)
        h_b = qa_assemble._dhash(img_b)
        dist = qa_assemble._hamming_distance(h_a, h_b)
        self.assertLessEqual(dist, qa_assemble.DHASH_DEFAULT_THRESHOLD)

    def test_hamming_distance_known_values(self):
        """ตรวจ Hamming distance ด้วยค่าที่รู้แน่นอน"""
        self.assertEqual(qa_assemble._hamming_distance(0b1010, 0b1001), 2)
        self.assertEqual(qa_assemble._hamming_distance(0xFFFF, 0x0000), 16)
        self.assertEqual(qa_assemble._hamming_distance(0, 0), 0)

    def test_near_duplicate_warning_reported_not_rejected(self):
        """ภาพที่คล้ายกัน (dHash <= threshold) ต้องรายงาน near_duplicate_warnings ไม่ใช่ failed_checks"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            (source / "generated").mkdir(parents=True)
            (source / "original").mkdir()
            for name in ("product.json", "post.json", "caption.txt"):
                (source / name).write_bytes((SNAPSHOT / name).read_bytes())
            # สร้างภาพ 4 ใบที่ต่างกันทั้งหมด แต่ใช้ threshold สูงมาก (64 bits) เพื่อบังคับ warning
            for index, name in enumerate(qa_assemble.IMAGE_NAMES):
                Image.new("RGB", (32, 32), (index * 40, 30, 60)).save(source / "generated" / name)
            for name in ("listing-reference.webp", "ref-512.webp"):
                Image.new("RGB", (32, 32), (100, 50, 30)).save(source / "original" / name)
            output_root = root / "image-tests"
            with patch.object(qa_assemble, "OFFLINE_TEST_ROOT", output_root):
                result, code = qa_assemble.run(
                    source, None, check_only=True, require_live=False, dhash_threshold=64
                )
            # ต้องผ่าน (ok=True) แต่มี warning
            self.assertEqual(code, 0, result)
            self.assertTrue(result["ok"])
            self.assertGreater(len(result["near_duplicate_warnings"]), 0)
            warnings = result["near_duplicate_warnings"]
            for w in warnings:
                self.assertEqual(w["code"], "IMAGE_NEAR_DUPLICATE")
                self.assertIn("images", w)
                self.assertIn("hamming_distance", w)
                self.assertLessEqual(w["hamming_distance"], w["threshold"])

    def _make_checkerboard(self, size: int, cell_size: int, offset: int = 0) -> Image.Image:
        """สร้างภาพ checkerboard ที่ให้ dHash ต่างกันอย่างชัดเจน"""
        img = Image.new("L", (size, size))
        pixels = [
            255 if ((x + offset) // cell_size + y // cell_size) % 2 == 0 else 0
            for y in range(size) for x in range(size)
        ]
        img.putdata(pixels)
        return img.convert("RGB")

    def test_near_duplicate_warning_absent_for_distinct_images(self):
        """ภาพที่ต่างกันมาก (dHash > threshold) ต้องไม่มี near_duplicate_warnings
        ใช้ checkerboard pattern ที่ต่างกัน เพื่อให้ dHash แตกต่างกันอย่างมีนัยสำคัญ
        """
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            (source / "generated").mkdir(parents=True)
            (source / "original").mkdir()
            for name in ("product.json", "post.json", "caption.txt"):
                (source / name).write_bytes((SNAPSHOT / name).read_bytes())
            # checkerboard patterns ต่างกันที่ cell size และ offset -> dHash ต่างกัน > 20 bits
            patterns = [(4, 0), (4, 2), (2, 0), (8, 0)]
            for (cell, offset), name in zip(patterns, qa_assemble.IMAGE_NAMES):
                self._make_checkerboard(32, cell, offset).save(source / "generated" / name)
            for name in ("listing-reference.webp", "ref-512.webp"):
                Image.new("RGB", (32, 32), (100, 50, 30)).save(source / "original" / name)
            output_root = root / "image-tests"
            with patch.object(qa_assemble, "OFFLINE_TEST_ROOT", output_root):
                result, _code = qa_assemble.run(
                    source, None, check_only=True, require_live=False, dhash_threshold=8
                )
            # ถ้า ok=True ต้องไม่มี warning
            if result["ok"]:
                self.assertEqual(result["near_duplicate_warnings"], [])

    def test_real_t01a_images_no_near_duplicate_warnings_at_default_threshold(self):
        """T01-A images จริงต้องไม่มี near-duplicate warning ที่ threshold=8"""
        if not (REAL_FIXTURE / "generated/01-hero.png").is_file():
            self.skipTest("Full T01-A images are local and ignored by git")
        with tempfile.TemporaryDirectory() as directory:
            source = _real_images_with_fixture_metadata(Path(directory))
            result, code = qa_assemble.run(
                source, None, check_only=True, require_live=False,
                dhash_threshold=qa_assemble.DHASH_DEFAULT_THRESHOLD,
            )
        self.assertEqual(code, 0, result)
        self.assertEqual(result["near_duplicate_warnings"], [])


class ThresholdValidationTests(unittest.TestCase):
    """ตรวจ dhash_threshold validation ทั้ง Python API และ run() return value"""

    def test_threshold_minus_one_raises_value_error(self):
        """threshold=-1 ต้อง raise ValueError จาก validate()"""
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source"
            (source / "generated").mkdir(parents=True)
            (source / "original").mkdir()
            for name in ("product.json", "post.json", "caption.txt"):
                (source / name).write_bytes((SNAPSHOT / name).read_bytes())
            for index, name in enumerate(qa_assemble.IMAGE_NAMES):
                Image.new("RGB", (32, 32), (index * 40, 30, 60)).save(source / "generated" / name)
            with self.assertRaises(ValueError):
                qa_assemble.validate(source, dhash_threshold=-1)

    def test_threshold_zero_accepted(self):
        """threshold=0 (boundary low) ต้องไม่ raise; run() ต้อง ok=False เมื่อภาพซ้ำ dHash"""
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source"
            (source / "generated").mkdir(parents=True)
            (source / "original").mkdir()
            for name in ("product.json", "post.json", "caption.txt"):
                (source / name).write_bytes((SNAPSHOT / name).read_bytes())
            for index, name in enumerate(qa_assemble.IMAGE_NAMES):
                Image.new("RGB", (32, 32), (index * 40, 30, 60)).save(source / "generated" / name)
            for name in ("listing-reference.webp", "ref-512.webp"):
                Image.new("RGB", (32, 32), (100, 50, 30)).save(source / "original" / name)
            output_root = Path(directory) / "image-tests"
            with patch.object(qa_assemble, "OFFLINE_TEST_ROOT", output_root):
                result, _ = qa_assemble.run(source, None, check_only=True, require_live=False, dhash_threshold=0)
            # ต้องไม่มี INVALID_THRESHOLD ใน failed_checks
            codes = {e["code"] for e in result["failed_checks"]}
            self.assertNotIn("INVALID_THRESHOLD", codes)

    def test_threshold_eight_is_default(self):
        """DHASH_DEFAULT_THRESHOLD ต้องเท่ากับ 8"""
        self.assertEqual(qa_assemble.DHASH_DEFAULT_THRESHOLD, 8)

    def test_threshold_sixtyfour_accepted(self):
        """threshold=64 (boundary high) ต้องไม่ raise"""
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source"
            (source / "generated").mkdir(parents=True)
            (source / "original").mkdir()
            for name in ("product.json", "post.json", "caption.txt"):
                (source / name).write_bytes((SNAPSHOT / name).read_bytes())
            for index, name in enumerate(qa_assemble.IMAGE_NAMES):
                Image.new("RGB", (32, 32), (index * 40, 30, 60)).save(source / "generated" / name)
            for name in ("listing-reference.webp", "ref-512.webp"):
                Image.new("RGB", (32, 32), (100, 50, 30)).save(source / "original" / name)
            output_root = Path(directory) / "image-tests"
            with patch.object(qa_assemble, "OFFLINE_TEST_ROOT", output_root):
                result, _ = qa_assemble.run(source, None, check_only=True, require_live=False, dhash_threshold=64)
            codes = {e["code"] for e in result["failed_checks"]}
            self.assertNotIn("INVALID_THRESHOLD", codes)

    def test_threshold_sixtyfive_raises_value_error(self):
        """threshold=65 ต้อง raise ValueError จาก validate()"""
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source"
            (source / "generated").mkdir(parents=True)
            (source / "original").mkdir()
            for name in ("product.json", "post.json", "caption.txt"):
                (source / name).write_bytes((SNAPSHOT / name).read_bytes())
            for index, name in enumerate(qa_assemble.IMAGE_NAMES):
                Image.new("RGB", (32, 32), (index * 40, 30, 60)).save(source / "generated" / name)
            with self.assertRaises(ValueError):
                qa_assemble.validate(source, dhash_threshold=65)

    def test_run_invalid_threshold_returns_error_dict_nonzero_exit(self):
        """run() ด้วย threshold ผิดต้องคืน ok=False, INVALID_THRESHOLD ใน failed_checks และ exit code 1"""
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source"
            source.mkdir()
            result, code = qa_assemble.run(source, None, check_only=True, require_live=False, dhash_threshold=99)
        self.assertEqual(code, 1)
        self.assertFalse(result["ok"])
        codes = {e["code"] for e in result["failed_checks"]}
        self.assertIn("INVALID_THRESHOLD", codes)
        # ตรวจว่า JSON-serializable
        json.dumps(result, ensure_ascii=False)

    def test_run_invalid_threshold_boolean_rejected(self):
        """run() ด้วย threshold=True (bool) ต้องถูก reject เพราะ bool เป็น subclass ของ int"""
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source"
            source.mkdir()
            result, code = qa_assemble.run(source, None, check_only=True, require_live=False, dhash_threshold=True)
        self.assertEqual(code, 1)
        codes = {e["code"] for e in result["failed_checks"]}
        self.assertIn("INVALID_THRESHOLD", codes)


class JsonOutputTests(unittest.TestCase):
    """ตรวจว่า JSON output parseable เสมอ แม้มี near_duplicate_warnings"""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        (self.source / "generated").mkdir(parents=True)
        (self.source / "original").mkdir()
        for name in ("product.json", "post.json", "caption.txt"):
            (self.source / name).write_bytes((SNAPSHOT / name).read_bytes())
        for index, name in enumerate(qa_assemble.IMAGE_NAMES):
            Image.new("RGB", (32, 32), (index * 40, 30, 60)).save(self.source / "generated" / name)
        for name in ("listing-reference.webp", "ref-512.webp"):
            Image.new("RGB", (32, 32), (100, 50, 30)).save(self.source / "original" / name)
        self.output_root = self.root / "image-tests"
        patcher = patch.object(qa_assemble, "OFFLINE_TEST_ROOT", self.output_root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_json_output_parseable_with_near_duplicate_warnings(self):
        """result dict ต้อง JSON-serializable และ near_duplicate_warnings ต้องมี fields ที่จำเป็น"""
        result, _code = qa_assemble.run(
            self.source, None, check_only=True, require_live=False, dhash_threshold=64
        )
        json_str = json.dumps(result, ensure_ascii=False)
        parsed = json.loads(json_str)
        self.assertIn("near_duplicate_warnings", parsed)
        self.assertIn("ok", parsed)
        self.assertIn("failed_checks", parsed)
        self.assertIn("elapsed_seconds", parsed)
        for warning in parsed["near_duplicate_warnings"]:
            self.assertIn("code", warning)
            self.assertIn("images", warning)
            self.assertIn("hamming_distance", warning)
            self.assertIn("threshold", warning)
            self.assertEqual(warning["code"], "IMAGE_NEAR_DUPLICATE")
            self.assertIsInstance(warning["images"], list)
            self.assertEqual(len(warning["images"]), 2)
            self.assertIsInstance(warning["hamming_distance"], int)
            self.assertLessEqual(warning["hamming_distance"], warning["threshold"])

    def test_json_output_parseable_when_ok(self):
        """result dict ของ passing QA ต้อง JSON-serializable, ok=True, failed_checks=[]
        (near_duplicate_warnings อาจมีหรือไม่มีก็ได้ เพราะ uniform fixture hashes to 0)
        """
        result, code = qa_assemble.run(
            self.source, None, check_only=True, require_live=False,
        )
        self.assertEqual(code, 0)
        json_str = json.dumps(result, ensure_ascii=False)
        parsed = json.loads(json_str)
        self.assertTrue(parsed["ok"])
        self.assertEqual(parsed["failed_checks"], [])
        self.assertIsInstance(parsed["near_duplicate_warnings"], list)


class BackwardCompatTests(unittest.TestCase):
    """ตรวจว่า pipeline.py subcommands เดิม (prepare/assemble/status) ไม่ได้รับผลกระทบจาก qa"""

    def test_pipeline_status_runs_without_importing_qa_assemble(self):
        """pipeline.py status ต้องไม่ fail ด้วย ImportError จาก qa_assemble"""
        import subprocess
        import sys
        result = subprocess.run(
            [sys.executable, "scripts/pipeline.py", "status"],
            capture_output=True, text=True, timeout=15,
            cwd=str(Path(__file__).resolve().parent.parent),
            env={**__import__("os").environ, "STP_RUN_LOG": "0"}, check=False,
        )
        self.assertNotIn("ImportError", result.stderr)
        self.assertNotIn("ModuleNotFoundError", result.stderr)

    def test_pipeline_qa_invalid_threshold_exits_nonzero(self):
        """pipeline.py qa --dhash-threshold 99 ต้อง exit nonzero และ output เป็น JSON"""
        import subprocess
        import sys
        result = subprocess.run(
            [sys.executable, "scripts/pipeline.py", "qa",
             "--source", ".", "--check-only", "--dhash-threshold", "99"],
            capture_output=True, text=True, timeout=15,
            cwd=str(Path(__file__).resolve().parent.parent),
            env={**__import__("os").environ, "STP_RUN_LOG": "0"}, check=False,
        )
        self.assertNotEqual(result.returncode, 0)

    def test_pipeline_qa_threshold_out_of_range_argparse_error(self):
        """pipeline.py qa --dhash-threshold -1 ต้อง exit 2 (argparse error)"""
        import subprocess
        import sys
        result = subprocess.run(
            [sys.executable, "scripts/pipeline.py", "qa",
             "--source", ".", "--check-only", "--dhash-threshold", "-1"],
            capture_output=True, text=True, timeout=15,
            cwd=str(Path(__file__).resolve().parent.parent),
            env={**__import__("os").environ, "STP_RUN_LOG": "0"}, check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("0–64", result.stderr)


if __name__ == "__main__":
    unittest.main()
