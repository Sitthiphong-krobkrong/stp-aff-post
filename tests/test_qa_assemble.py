import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from scripts import qa_assemble


SNAPSHOT = Path(__file__).resolve().parent.parent / "reports/evidence/T01-A/test-package"
REAL_FIXTURE = Path(__file__).resolve().parent.parent / "output/research/image-tests/T01-A-2026-12-05-kades"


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
        result, code = qa_assemble.run(REAL_FIXTURE, None, check_only=True, require_live=False)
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


if __name__ == "__main__":
    unittest.main()
