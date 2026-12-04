"""
verify_link — ตรวจ affiliate link ด้วย CLI (ไม่ต้องเปิด browser)
ใช้ urllib follow redirect แล้ว match item_id จาก final URL
"""

import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path


@dataclass
class LinkCheckResult:
    affiliate_link: str
    expected_item_id: str
    final_url: str
    matched: bool
    found_item_id: str
    error: str

    def to_dict(self) -> dict:
        return {
            "affiliate_link": self.affiliate_link,
            "expected_item_id": self.expected_item_id,
            "final_url": self.final_url,
            "matched": self.matched,
            "found_item_id": self.found_item_id,
            "error": self.error,
        }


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


def check_link(affiliate_link: str, expected_item_id: str, timeout: int = 15) -> LinkCheckResult:
    """Follow redirect ของ affiliate link แล้ว match item_id"""
    if not affiliate_link:
        return LinkCheckResult(
            affiliate_link=affiliate_link,
            expected_item_id=expected_item_id,
            final_url="",
            matched=False,
            found_item_id="",
            error="empty link",
        )

    try:
        req = urllib.request.Request(
            affiliate_link,
            headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            final_url = resp.url
    except Exception as e:
        return LinkCheckResult(
            affiliate_link=affiliate_link,
            expected_item_id=expected_item_id,
            final_url="",
            matched=False,
            found_item_id="",
            error=str(e),
        )

    found_id = extract_item_id_from_url(final_url)
    matched = bool(found_id and found_id == str(expected_item_id))

    return LinkCheckResult(
        affiliate_link=affiliate_link,
        expected_item_id=expected_item_id,
        final_url=final_url,
        matched=matched,
        found_item_id=found_id,
        error="",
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
