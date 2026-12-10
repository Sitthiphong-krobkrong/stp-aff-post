"""
Unit tests for T05 — Affiliate link QA in verify_link.py
ตรวจ error classification: invalid, transient, login_challenge
"""

import sys
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import json
import tempfile

from scripts import verify_link
from scripts.verify_link import ErrorKind, LinkCheckResult, _is_login_challenge, check_link, check_links_parallel


def _hop(*locations):
    """side_effect สำหรับ _next_hop: คืน Location ทีละ hop แล้ว None (ถึงปลายทาง)"""
    return list(locations) + [None]


class ErrorKindClassificationTests(unittest.TestCase):
    """ตรวจว่า check_link แยก error_kind ได้ถูกต้อง"""

    def test_matched_link_returns_none_error_kind(self):
        """link ที่ redirect ถึงสินค้าถูก item_id → error_kind=NONE"""
        with patch("scripts.verify_link._next_hop") as mock_open:
            mock_open.return_value = "https://shopee.co.th/product/123/99887766554?utm_content=x"
            result = check_link("https://shp.ee/abc", "99887766554")
        self.assertTrue(result.matched)
        self.assertEqual(result.error_kind, ErrorKind.NONE)

    def test_empty_link_returns_invalid(self):
        """link ว่าง → error_kind=INVALID"""
        result = check_link("", "12345")
        self.assertFalse(result.matched)
        self.assertEqual(result.error_kind, ErrorKind.INVALID)

    def test_http_404_returns_invalid(self):
        """HTTP 404 → error_kind=INVALID (ไม่ต้อง retry)"""
        with patch("scripts.verify_link._next_hop") as mock_open:
            mock_open.side_effect = urllib.error.HTTPError(
                "https://shp.ee/x", 404, "Not Found", {}, None
            )
            result = check_link("https://shp.ee/x", "12345", retries=0)
        self.assertFalse(result.matched)
        self.assertEqual(result.error_kind, ErrorKind.INVALID)

    def test_timeout_returns_transient(self):
        """Timeout → error_kind=TRANSIENT"""
        with patch("scripts.verify_link._next_hop") as mock_open:
            mock_open.side_effect = TimeoutError("timed out")
            result = check_link("https://shp.ee/x", "12345", retries=0)
        self.assertFalse(result.matched)
        self.assertEqual(result.error_kind, ErrorKind.TRANSIENT)

    def test_url_error_returns_transient(self):
        """urllib.error.URLError (network) → error_kind=TRANSIENT"""
        with patch("scripts.verify_link._next_hop") as mock_open:
            mock_open.side_effect = urllib.error.URLError("connection refused")
            result = check_link("https://shp.ee/x", "12345", retries=0)
        self.assertFalse(result.matched)
        self.assertEqual(result.error_kind, ErrorKind.TRANSIENT)

    def test_login_challenge_returns_login_challenge(self):
        """redirect ไป /login → error_kind=LOGIN_CHALLENGE"""
        with patch("scripts.verify_link._next_hop") as mock_open:
            mock_open.return_value = "https://shopee.co.th/login?next=..."
            result = check_link("https://shp.ee/x", "12345", retries=0)
        self.assertFalse(result.matched)
        self.assertEqual(result.error_kind, ErrorKind.LOGIN_CHALLENGE)

    def test_item_id_mismatch_returns_invalid(self):
        """redirect OK แต่ item_id ไม่ตรง → error_kind=INVALID"""
        with patch("scripts.verify_link._next_hop") as mock_open:
            mock_open.return_value = "https://shopee.co.th/shop/123/WRONG_ID"
            result = check_link("https://shp.ee/x", "99999", retries=0)
        self.assertFalse(result.matched)
        self.assertEqual(result.error_kind, ErrorKind.INVALID)


class TransientRetryTests(unittest.TestCase):
    """ตรวจ bounded retry สำหรับ transient errors"""

    def test_transient_retries_up_to_limit(self):
        """transient error ต้อง retry ตามจำนวนที่กำหนด"""
        with patch("scripts.verify_link._next_hop") as mock_open, \
             patch("scripts.verify_link.time.sleep"):
            mock_open.side_effect = TimeoutError("timeout")
            result = check_link("https://shp.ee/x", "12345", retries=2)
        # 3 total attempts (1 original + 2 retries)
        self.assertEqual(mock_open.call_count, 3)
        self.assertEqual(result.error_kind, ErrorKind.TRANSIENT)

    def test_transient_succeeds_on_retry(self):
        """transient error แล้ว retry สำเร็จ → matched"""
        responses = [
            TimeoutError("first try"),
            "https://shopee.co.th/product/123/55566677788",
        ]
        with patch("scripts.verify_link._next_hop") as mock_open, \
             patch("scripts.verify_link.time.sleep"):
            mock_open.side_effect = responses
            result = check_link("https://shp.ee/x", "55566677788", retries=1)
        self.assertTrue(result.matched)
        self.assertEqual(result.error_kind, ErrorKind.NONE)

    def test_invalid_404_does_not_retry(self):
        """HTTP 404 ไม่ retry — invalid ทันที"""
        with patch("scripts.verify_link._next_hop") as mock_open:
            mock_open.side_effect = urllib.error.HTTPError(
                "https://shp.ee/x", 404, "Not Found", {}, None
            )
            result = check_link("https://shp.ee/x", "12345", retries=2)
        self.assertEqual(mock_open.call_count, 1)  # ไม่ retry


class NoLandingTests(unittest.TestCase):
    """ต้องหยุดทันทีที่เห็น item_id — ไม่โหลดหน้าสินค้าปลายทาง (ลด self-click)"""

    def test_stops_at_first_url_with_item_id(self):
        with patch("scripts.verify_link._next_hop") as mock_hop:
            mock_hop.side_effect = _hop(
                "https://shopee.co.th/opaanlp/930795898/23315758815?mmp_pid=x",
                "https://shopee.co.th/product/930795898/23315758815",
            )
            result = check_link("https://s.shopee.co.th/abc", "23315758815", retries=0)
        self.assertTrue(result.matched)
        self.assertEqual(mock_hop.call_count, 1)

    def test_follows_intermediate_hop_without_item_id(self):
        with patch("scripts.verify_link._next_hop") as mock_hop:
            mock_hop.side_effect = _hop(
                "https://shope.ee/intermediate",
                "https://shopee.co.th/opaanlp/1/555",
            )
            result = check_link("https://s.shopee.co.th/abc", "555", retries=0)
        self.assertTrue(result.matched)
        self.assertEqual(mock_hop.call_count, 2)

    def test_link_already_has_item_id_makes_no_request(self):
        with patch("scripts.verify_link._next_hop") as mock_hop:
            result = check_link("https://shopee.co.th/product/1/777", "777", retries=0)
        self.assertTrue(result.matched)
        mock_hop.assert_not_called()

    def test_no_redirect_terminal_without_item_id_is_invalid(self):
        with patch("scripts.verify_link._next_hop", return_value=None):
            result = check_link("https://s.shopee.co.th/abc", "777", retries=0)
        self.assertFalse(result.matched)
        self.assertEqual(result.error_kind, ErrorKind.INVALID)


class VerifyCacheTests(unittest.TestCase):
    """link ที่ matched แล้วต้องไม่ถูกยิงซ้ำ"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._patch = patch.object(verify_link, "VERIFY_CACHE_PATH", Path(self._tmp.name) / "cache.json")
        self._patch.start()

    def tearDown(self):
        self._patch.stop()
        self._tmp.cleanup()

    def test_second_call_uses_cache(self):
        with patch("scripts.verify_link._next_hop") as mock_hop:
            mock_hop.side_effect = _hop("https://shopee.co.th/opaanlp/1/888")
            first = check_links_parallel([("https://s.shopee.co.th/x", "888")])
            second = check_links_parallel([("https://s.shopee.co.th/x", "888")])
        self.assertTrue(first[0].matched and second[0].matched)
        self.assertEqual(mock_hop.call_count, 1)

    def test_failed_result_not_cached(self):
        with patch("scripts.verify_link._next_hop", side_effect=TimeoutError("t")):
            check_links_parallel([("https://s.shopee.co.th/y", "999")])
        self.assertFalse(verify_link.VERIFY_CACHE_PATH.exists())

    def test_cache_ignored_when_item_id_differs(self):
        verify_link.VERIFY_CACHE_PATH.write_text(json.dumps({
            "https://s.shopee.co.th/z": {"matched": True, "expected_item_id": "111", "final_url": "u"}
        }))
        with patch("scripts.verify_link._next_hop") as mock_hop:
            mock_hop.side_effect = _hop("https://shopee.co.th/opaanlp/1/222")
            res = check_links_parallel([("https://s.shopee.co.th/z", "222")])
        self.assertTrue(res[0].matched)
        self.assertEqual(mock_hop.call_count, 1)

    def test_use_cache_false_always_requests(self):
        with patch("scripts.verify_link._next_hop") as mock_hop:
            mock_hop.side_effect = _hop("https://shopee.co.th/opaanlp/1/333") * 2
            check_links_parallel([("https://s.shopee.co.th/w", "333")], use_cache=False)
        self.assertEqual(mock_hop.call_count, 1)
        self.assertFalse(verify_link.VERIFY_CACHE_PATH.exists())


class LoginChallengeDetectionTests(unittest.TestCase):
    def test_login_url_detected(self):
        self.assertTrue(_is_login_challenge("https://shopee.co.th/login?next=x"))

    def test_passport_url_detected(self):
        self.assertTrue(_is_login_challenge("https://shopee.co.th/passport/login"))

    def test_valid_product_url_not_challenge(self):
        self.assertFalse(_is_login_challenge("https://shopee.co.th/shop/123/456"))


if __name__ == "__main__":
    unittest.main()
