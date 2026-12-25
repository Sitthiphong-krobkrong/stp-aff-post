"""
chrome_cookies — อ่าน cookie Shopee Affiliate จาก Chrome profile บน Mac → .shopee_session.json

ใช้แทน export_cookies.js (document.cookie อ่าน HttpOnly เช่น SPC_U / SPC_STK ไม่ได้)
- key ถอดรหัสมาจาก macOS Keychain "Chrome Safe Storage" (ครั้งแรกจะมี popup ให้กด Allow / Always Allow)
- ถอดรหัส AES-128-CBC ด้วย `openssl` ที่มีในเครื่อง (ไม่เพิ่ม Python dependency)
- ไม่ print ค่า cookie ใดๆ — แสดงเฉพาะชื่อ; ไฟล์ output permission 600 (gitignored)

Usage (รันใน Terminal ของ STP เอง — ต้องเข้าถึง Chrome profile + Keychain):
    python3 scripts/chrome_cookies.py [--profile-name "Stp.picks.014"] [--out .shopee_session.json] [--check]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

CHROME_DIR = Path.home() / "Library/Application Support/Google/Chrome"
KEYCHAIN_SERVICE = "Chrome Safe Storage"
HOST_SUFFIX = "shopee.co.th"
TARGET_HOST = "affiliate.shopee.co.th"
REQUIRED = ("SPC_F", "SPC_U", "SPC_STK", "csrftoken")  # CTOKEN มีบางบัญชี
_SALT = b"saltysalt"
_IV = b" " * 16


def find_profile_dir(local_state: dict, profile_name: str) -> str | None:
    """หา folder ของ profile จากชื่อที่แสดงใน Chrome (Local State → profile.info_cache)"""
    for folder, info in (local_state.get("profile", {}).get("info_cache") or {}).items():
        if info.get("name") == profile_name:
            return folder
    return None


def derive_key(password: bytes) -> bytes:
    """Chrome macOS: PBKDF2-HMAC-SHA1(password, 'saltysalt', 1003 รอบ, 16 bytes)"""
    return hashlib.pbkdf2_hmac("sha1", password, _SALT, 1003, 16)


def _aes_cbc_decrypt(data: bytes, key: bytes) -> bytes:
    """ถอดรหัสผ่าน openssl (ข้อมูลส่งทาง stdin; ไม่เขียนลงดิสก์)"""
    proc = subprocess.run(
        ["openssl", "enc", "-d", "-aes-128-cbc", "-K", key.hex(), "-iv", _IV.hex()],
        input=data, capture_output=True, check=True,
    )
    return proc.stdout  # openssl ตัด PKCS7 padding ให้แล้ว


def decrypt_value(encrypted: bytes, key: bytes, host_hash_prefix: bool, decrypt=_aes_cbc_decrypt) -> str:
    """encrypted_value รูปแบบ b'v10' + ciphertext; Chrome DB version >= 24 มี SHA256(host) 32 bytes นำหน้า plaintext"""
    if not encrypted.startswith(b"v10"):
        raise ValueError("unsupported cookie encryption version")
    plain = decrypt(encrypted[3:], key)
    if host_hash_prefix:
        plain = plain[32:]
    return plain.decode("utf-8")


def select_cookies(rows: list[tuple[str, str, str]]) -> dict[str, str]:
    """rows = (host_key, name, value); ถ้าชื่อซ้ำให้ host ที่เจาะจงกว่า (affiliate.*) ชนะ"""
    chosen: dict[str, tuple[int, str]] = {}
    for host, name, value in rows:
        if not host.lstrip(".").endswith(HOST_SUFFIX) or not value:
            continue
        rank = 2 if host.lstrip(".") == TARGET_HOST else 1
        if name not in chosen or rank > chosen[name][0]:
            chosen[name] = (rank, value)
    return {name: v for name, (_r, v) in chosen.items()}


def write_session(cookies: dict[str, str], out: Path) -> None:
    """เขียนไฟล์ permission 600 ตั้งแต่สร้าง (ไม่เปิดให้คนอื่นอ่านแม้ชั่วขณะ)"""
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(cookies, f, indent=2)
    os.chmod(out, 0o600)


def _keychain_password() -> bytes:
    proc = subprocess.run(
        ["security", "find-generic-password", "-w", "-s", KEYCHAIN_SERVICE],
        capture_output=True, check=True,
    )
    return proc.stdout.strip()


def read_chrome_cookies(profile_name: str) -> dict[str, str]:
    local_state = json.loads((CHROME_DIR / "Local State").read_text(encoding="utf-8"))
    folder = find_profile_dir(local_state, profile_name)
    if not folder:
        raise SystemExit(f"ไม่พบ Chrome profile ชื่อ {profile_name!r}")
    db_src = CHROME_DIR / folder / "Cookies"
    key = derive_key(_keychain_password())
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "Cookies"
        shutil.copy2(db_src, db)  # Chrome lock ไฟล์ไว้ อ่านจาก copy แทน
        con = sqlite3.connect(db)
        try:
            meta = dict(con.execute("SELECT key, value FROM meta").fetchall())
            host_hash = int(meta.get("version", 0)) >= 24
            raw = con.execute(
                "SELECT host_key, name, encrypted_value FROM cookies WHERE host_key LIKE ?",
                (f"%{HOST_SUFFIX}",),
            ).fetchall()
        finally:
            con.close()
    rows = []
    for host, name, enc in raw:
        try:
            rows.append((host, name, decrypt_value(enc, key, host_hash)))
        except (ValueError, UnicodeDecodeError, subprocess.CalledProcessError):
            continue  # cookie ที่ถอดไม่ได้ข้ามไป ไม่ล้มทั้งชุด
    return select_cookies(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Export Shopee Affiliate cookies from Chrome profile")
    parser.add_argument("--profile-name", default="Stp.picks.014", help="ชื่อ profile ใน Chrome (default: Stp.picks.014)")
    parser.add_argument("--out", default=".shopee_session.json", help="ไฟล์ output (gitignored)")
    parser.add_argument("--check", action="store_true", help="รัน check-ready --check-cookie ต่อทันที")
    args = parser.parse_args()

    cookies = read_chrome_cookies(args.profile_name)
    missing = [n for n in REQUIRED if n not in cookies]
    write_session(cookies, Path(args.out))
    print(json.dumps({"written": args.out, "cookie_names": sorted(cookies), "missing_required": missing},
                     ensure_ascii=False))
    if missing:
        print("WARNING: ขาด cookie สำคัญ — login Shopee Affiliate ใน Chrome profile นี้ก่อน", file=sys.stderr)
    if args.check:
        return subprocess.run([sys.executable, "scripts/pipeline.py", "check-ready", "--check-cookie"], check=False).returncode
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
