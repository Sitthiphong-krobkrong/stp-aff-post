"""Unit tests: chrome_cookies — ส่วนที่ไม่แตะ Keychain / Chrome profile จริง"""

import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import chrome_cookies as cc


def _encrypt(plain: bytes, key: bytes) -> bytes:
    out = subprocess.run(["openssl", "enc", "-aes-128-cbc", "-K", key.hex(), "-iv", (b" " * 16).hex()],
                         input=plain, capture_output=True, check=True).stdout
    return b"v10" + out


class ChromeCookieTests(unittest.TestCase):
    def test_find_profile_dir(self):
        ls = {"profile": {"info_cache": {"Default": {"name": "Me"}, "Profile 3": {"name": "STP Picks"}}}}
        self.assertEqual(cc.find_profile_dir(ls, "STP Picks"), "Profile 3")
        self.assertIsNone(cc.find_profile_dir(ls, "Nope"))

    def test_decrypt_roundtrip_with_and_without_host_hash(self):
        key = cc.derive_key(b"pw")
        self.assertEqual(len(key), 16)
        self.assertEqual(cc.decrypt_value(_encrypt(b"abc123", key), key, False), "abc123")
        prefixed = hashlib.sha256(b".shopee.co.th").digest() + b"abc123"
        self.assertEqual(cc.decrypt_value(_encrypt(prefixed, key), key, True), "abc123")

    def test_rejects_unknown_version(self):
        with self.assertRaises(ValueError):
            cc.decrypt_value(b"v11xxxx", b"k" * 16, False, decrypt=lambda d, k: d)

    def test_select_prefers_affiliate_host_and_filters_domain(self):
        rows = [(".shopee.co.th", "SPC_U", "a"), ("affiliate.shopee.co.th", "SPC_U", "b"),
                (".evil.com", "SPC_F", "x"), (".shopee.co.th", "empty", "")]
        self.assertEqual(cc.select_cookies(rows), {"SPC_U": "b"})

    def test_write_session_is_private(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "s.json"
            cc.write_session({"SPC_U": "v"}, out)
            self.assertEqual(stat.S_IMODE(os.stat(out).st_mode), 0o600)
            self.assertEqual(json.loads(out.read_text()), {"SPC_U": "v"})


if __name__ == "__main__":
    unittest.main()
