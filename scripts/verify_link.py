"""
verify_link — ตรวจ affiliate link ด้วย CLI (ไม่ต้องเปิด browser)
ใช้ urllib follow redirect แล้ว match item_id จาก final URL
แยก error ประเภท: invalid (404/bad URL), transient (timeout/network),
login_challenge (redirect ไป Shopee login/passport)
"""

import json
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class ErrorKind(str, Enum):
    NONE = "none"               # ไม่มี error (ผ่าน)
    INVALID = "invalid"         # link ไม่ valid: 404, bad URL, item_id ไม่ตรง
    TRANSIENT = "transient"     # network/timeout — อาจลองใหม่ได้
    LOGIN_CHALLENGE = "login_challenge"  # redirect ไป Shopee login/passport


@dataclass
class LinkCheckResult:
    affiliate_link: str
    expected_item_id: str
    final_url: str
    matched: bool
    found_item_id: str
    error: str
    error_kind: ErrorKind = field(default=ErrorKind.NONE)

    def to_dict(self) -> dict:
        return {
            "affiliate_link": self.affiliate_link,
            "expected_item_id": self.expected_item_id,
            "final_url": self.final_url,
            "matched": self.matched,
            "found_item_id": self.found_item_id,
            "error": self.error,
            "error_kind": self.error_kind.value,
        }


def _is_login_challenge(url: str) -> bool:
    """ตรวจว่า final URL เป็นหน้า login/passport (session หมดอายุหรือ blocked)"""
    return bool(re.search(r"[/.]shopee\.co\.th/(login|passport)", url, re.I))


# pattern ที่ Shopee ใช้ใน URL สินค้า
ITEM_ID_PATTERNS = [
    re.compile(r"i\.(\d+)\.(\d+)"),          # /i.shopid.itemid
    re.compile(r"[?&]itemid=(\d+)", re.I),    # ?itemid=xxx
    re.compile(r"/product/(\d+)/(\d+)"),       # /product/shopid/itemid
    re.compile(r"/opaanlp/(\d+)/(\d+)(?:[/?#]|$)"),  # affiliate landing path
]


def extract_item_id_from_url(url: str) -> str:
    """ดึง item_id จาก Shopee URL"""
    for pattern in ITEM_ID_PATTERNS:
        m = pattern.search(url)
        if m:
            # pattern แรกและสาม: group สุดท้ายคือ item_id
            return m.group(m.lastindex)
    return ""


def check_link(
    affiliate_link: str,
    expected_item_id: str,
    timeout: int = 15,
    retries: int = 2,
) -> LinkCheckResult:
    """Follow redirect ของ affiliate link แล้ว match item_id
    - retries: จำนวนครั้งลองซ้ำสำหรับ transient errors (default 2 ครั้ง, รวมครั้งแรก = 3 total)
    """
    if not affiliate_link:
        return LinkCheckResult(
            affiliate_link=affiliate_link,
            expected_item_id=expected_item_id,
            final_url="",
            matched=False,
            found_item_id="",
            error="empty link",
            error_kind=ErrorKind.INVALID,
        )

    last_error = ""
    last_kind = ErrorKind.NONE

    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(
                affiliate_link,
                headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                final_url = resp.url
                break  # สำเร็จ
        except urllib.error.HTTPError as e:
            # HTTP 4xx/5xx — invalid หรือ server error
            last_error = str(e)
            last_kind = ErrorKind.INVALID if e.code < 500 else ErrorKind.TRANSIENT
            if last_kind == ErrorKind.INVALID:
                return LinkCheckResult(
                    affiliate_link=affiliate_link,
                    expected_item_id=expected_item_id,
                    final_url="",
                    matched=False,
                    found_item_id="",
                    error=last_error,
                    error_kind=last_kind,
                )
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last_error = str(e)
            last_kind = ErrorKind.TRANSIENT
        except Exception as e:
            last_error = str(e)
            last_kind = ErrorKind.TRANSIENT

        if attempt < retries:
            time.sleep(1)
    else:
        return LinkCheckResult(
            affiliate_link=affiliate_link,
            expected_item_id=expected_item_id,
            final_url="",
            matched=False,
            found_item_id="",
            error=last_error,
            error_kind=last_kind,
        )

    if _is_login_challenge(final_url):
        return LinkCheckResult(
            affiliate_link=affiliate_link,
            expected_item_id=expected_item_id,
            final_url=final_url,
            matched=False,
            found_item_id="",
            error="redirect to login/passport",
            error_kind=ErrorKind.LOGIN_CHALLENGE,
        )

    found_id = extract_item_id_from_url(final_url)
    matched = bool(found_id and found_id == str(expected_item_id))
    error_kind = ErrorKind.NONE if matched else ErrorKind.INVALID

    return LinkCheckResult(
        affiliate_link=affiliate_link,
        expected_item_id=expected_item_id,
        final_url=final_url,
        matched=matched,
        found_item_id=found_id,
        error="" if matched else f"item_id mismatch: found {found_id!r} expected {expected_item_id!r}",
        error_kind=error_kind,
    )


def check_links_parallel(
    links: list[tuple[str, str]], max_workers: int = 5
) -> list[LinkCheckResult]:
    """ตรวจหลาย link พร้อมกัน — input: [(affiliate_link, expected_item_id), ...]"""
    results: list[LinkCheckResult | None] = [None] * len(links)
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {
            pool.submit(check_link, link, item_id): index
            for index, (link, item_id) in enumerate(links)
        }
        for future in as_completed(futures):
            results[futures[future]] = future.result()
    return [result for result in results if result is not None]


def check_package_dir(package_dir: Path) -> LinkCheckResult:
    """ตรวจ affiliate link จาก product.json ใน package directory"""
    product_json = package_dir / "product.json"
    if not product_json.exists():
        return LinkCheckResult("", "", "", False, "", f"no product.json in {package_dir}")

    data = json.loads(product_json.read_text(encoding="utf-8"))
    link = data.get("affiliate_link", "")
    item_id = str(data.get("item_id", ""))
    return check_link(link, item_id)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    import argparse

    parser = argparse.ArgumentParser(description="Verify affiliate link redirects")
    parser.add_argument("--link", help="Affiliate link to check")
    parser.add_argument("--item-id", help="Expected Shopee item_id")
    parser.add_argument("--package", help="Package directory with product.json")
    parser.add_argument("--handoff", help="Handoff JSON — verify all products")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    parser.add_argument("--update", action="store_true", help="Write result back to product.json (requires --package)")
    args = parser.parse_args()

    results: list[LinkCheckResult] = []

    if args.handoff:
        handoff = json.loads(Path(args.handoff).read_text(encoding="utf-8"))
        links = [
            (p["affiliate_link"], str(p["item_id"]))
            for p in handoff.get("products", [])
        ]
        results = check_links_parallel(links)
    elif args.package:
        results = [check_package_dir(Path(args.package))]
        if args.update:
            product_json = Path(args.package) / "product.json"
            if product_json.exists():
                data = json.loads(product_json.read_text(encoding="utf-8"))
                data["affiliate_link_destination_check"] = results[0].to_dict()
                product_json.write_text(
                    json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
                print(f"Updated {product_json}")
    elif args.link and args.item_id:
        results = [check_link(args.link, args.item_id)]
    else:
        parser.print_help()
        sys.exit(1)

    if args.json:
        print(json.dumps([r.to_dict() for r in results], ensure_ascii=False, indent=2))
    else:
        for r in results:
            status = "PASS" if r.matched else "FAIL"
            print(f"[{status}] item_id={r.expected_item_id}")
            if r.final_url:
                print(f"  final_url: {r.final_url}")
            if r.found_item_id and not r.matched:
                print(f"  found_id:  {r.found_item_id} (expected {r.expected_item_id})")
            if r.error:
                print(f"  error:     {r.error}")


if __name__ == "__main__":
    main()
