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

from scripts.verify_link import ErrorKind, LinkCheckResult, _is_login_challenge, check_link


def _mock_response(url: str):
    resp = MagicMock()
    resp.url = url
    resp.__enter__ = lambda s: s
    resp.__exit__ = MagicMock(return_value=False)
    return resp


class ErrorKindClassificationTests(unittest.TestCase):
    """ตรวจว่า check_link แยก error_kind ได้ถูกต้อง"""

    def test_matched_link_returns_none_error_kind(self):
        """link ที่ redirect ถึงสินค้าถูก item_id → error_kind=NONE"""
        with patch("scripts.verify_link.urllib.request.urlopen") as mock_open:
            mock_open.return_value = _mock_response(
                "https://shopee.co.th/product/123/99887766554?utm_content=x"
            )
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
        with patch("scripts.verify_link.urllib.request.urlopen") as mock_open:
            mock_open.side_effect = urllib.error.HTTPError(
                "https://shp.ee/x", 404, "Not Found", {}, None
            )
            result = check_link("https://shp.ee/x", "12345", retries=0)
        self.assertFalse(result.matched)
        self.assertEqual(result.error_kind, ErrorKind.INVALID)

    def test_timeout_returns_transient(self):
        """Timeout → error_kind=TRANSIENT"""
        with patch("scripts.verify_link.urllib.request.urlopen") as mock_open:
            mock_open.side_effect = TimeoutError("timed out")
            result = check_link("https://shp.ee/x", "12345", retries=0)
        self.assertFalse(result.matched)
        self.assertEqual(result.error_kind, ErrorKind.TRANSIENT)

    def test_url_error_returns_transient(self):
        """urllib.error.URLError (network) → error_kind=TRANSIENT"""
        with patch("scripts.verify_link.urllib.request.urlopen") as mock_open:
            mock_open.side_effect = urllib.error.URLError("connection refused")
            result = check_link("https://shp.ee/x", "12345", retries=0)
        self.assertFalse(result.matched)
        self.assertEqual(result.error_kind, ErrorKind.TRANSIENT)

    def test_login_challenge_returns_login_challenge(self):
        """redirect ไป /login → error_kind=LOGIN_CHALLENGE"""
        with patch("scripts.verify_link.urllib.request.urlopen") as mock_open:
            mock_open.return_value = _mock_response(
                "https://shopee.co.th/login?next=..."
            )
            result = check_link("https://shp.ee/x", "12345", retries=0)
        self.assertFalse(result.matched)
        self.assertEqual(result.error_kind, ErrorKind.LOGIN_CHALLENGE)

    def test_item_id_mismatch_returns_invalid(self):
        """redirect OK แต่ item_id ไม่ตรง → error_kind=INVALID"""
        with patch("scripts.verify_link.urllib.request.urlopen") as mock_open:
            mock_open.return_value = _mock_response(
                "https://shopee.co.th/shop/123/WRONG_ID"
            )
            result = check_link("https://shp.ee/x", "99999", retries=0)
        self.assertFalse(result.matched)
        self.assertEqual(result.error_kind, ErrorKind.INVALID)


class TransientRetryTests(unittest.TestCase):
    """ตรวจ bounded retry สำหรับ transient errors"""

    def test_transient_retries_up_to_limit(self):
        """transient error ต้อง retry ตามจำนวนที่กำหนด"""
        with patch("scripts.verify_link.urllib.request.urlopen") as mock_open, \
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
            _mock_response("https://shopee.co.th/product/123/55566677788"),
        ]
        with patch("scripts.verify_link.urllib.request.urlopen") as mock_open, \
             patch("scripts.verify_link.time.sleep"):
            mock_open.side_effect = responses
            result = check_link("https://shp.ee/x", "55566677788", retries=1)
        self.assertTrue(result.matched)
        self.assertEqual(result.error_kind, ErrorKind.NONE)

    def test_invalid_404_does_not_retry(self):
        """HTTP 404 ไม่ retry — invalid ทันที"""
        with patch("scripts.verify_link.urllib.request.urlopen") as mock_open:
            mock_open.side_effect = urllib.error.HTTPError(
                "https://shp.ee/x", 404, "Not Found", {}, None
            )
            result = check_link("https://shp.ee/x", "12345", retries=2)
        self.assertEqual(mock_open.call_count, 1)  # ไม่ retry


class LoginChallengeDetectionTests(unittest.TestCase):
    def test_login_url_detected(self):
        self.assertTrue(_is_login_challenge("https://shopee.co.th/login?next=x"))

    def test_passport_url_detected(self):
        self.assertTrue(_is_login_challenge("https://shopee.co.th/passport/login"))

    def test_valid_product_url_not_challenge(self):
        self.assertFalse(_is_login_challenge("https://shopee.co.th/shop/123/456"))


if __name__ == "__main__":
    unittest.main()
