"""
verify_link — ตรวจ affiliate link ด้วย CLI (ไม่ต้องเปิด browser)
ไล่ redirect ทีละ hop แล้ว match item_id โดยไม่โหลดหน้าสินค้าปลายทาง
ผลที่ผ่านแล้วเก็บใน output/link_verify_cache.json — ไม่ตรวจ link เดิมซ้ำ (ลด self-click)
แยก error ประเภท: invalid (404/bad URL), transient (timeout/network),
login_challenge (redirect ไป Shopee login/passport)
"""

import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Bangkok")


def _now() -> datetime:
    """นาฬิกาเดียวของโมดูล (เทสต์ patch ตรงนี้); ใช้ตอนตรวจลิงก์จริงเท่านั้น"""
    return datetime.now(TZ)


def _same_bangkok_day(checked_at: str, today: date) -> bool:
    """checked_at ต้องมี timezone และตรงกับวันนี้ตาม Asia/Bangkok; ไม่มี/อ่านไม่ได้ = ไม่ใช่วันนี้"""
    try:
        at = datetime.fromisoformat(str(checked_at))
    except ValueError:
        return False
    return at.tzinfo is not None and at.astimezone(TZ).date() == today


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
    # เวลาที่ตรวจปลายทางลิงก์จริง (ISO, Asia/Bangkok); ว่าง = ไม่เคยตรวจจริง
    # หมายเหตุ: นี่คือหลักฐานปลายทางลิงก์เท่านั้น ไม่เกี่ยวกับราคา/สต็อก (offer_live_check)
    checked_at: str = ""

    def to_dict(self) -> dict:
        return {
            "affiliate_link": self.affiliate_link,
            "expected_item_id": self.expected_item_id,
            "final_url": self.final_url,
            "matched": self.matched,
            "found_item_id": self.found_item_id,
            "error": self.error,
            "error_kind": self.error_kind.value,
            "checked_at": self.checked_at,
        }


def _is_login_challenge(url: str) -> bool:
    """ตรวจว่า final URL เป็นหน้า login/passport (session หมดอายุหรือ blocked)"""
    return bool(re.search(r"[/.]shopee\.co\.th/(login|passport)", url, re.IGNORECASE))


# pattern ที่ Shopee ใช้ใน URL สินค้า
ITEM_ID_PATTERNS = [
    re.compile(r"i\.(\d+)\.(\d+)"),          # /i.shopid.itemid
    re.compile(r"[?&]itemid=(\d+)", re.IGNORECASE),    # ?itemid=xxx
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


MAX_HOPS = 5
_USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """ไม่ follow redirect อัตโนมัติ — 3xx จะถูก raise เป็น HTTPError ให้อ่าน Location เอง"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_NO_REDIRECT_OPENER = urllib.request.build_opener(_NoRedirect)


def _next_hop(url: str, timeout: int) -> str | None:
    """ยิง 1 request แบบไม่ follow redirect
    คืน absolute Location ถ้าเป็น 3xx, คืน None ถ้าเป็น 2xx (ถึงปลายทางแล้ว)
    HTTPError 4xx/5xx และ network error ถูก raise ต่อให้ caller จัดการ
    """
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    try:
        with _NO_REDIRECT_OPENER.open(req, timeout=timeout):
            return None
    except urllib.error.HTTPError as e:
        if 300 <= e.code < 400:
            location = e.headers.get("Location", "") if e.headers else ""
            if location:
                return urllib.parse.urljoin(url, location)
        raise


def _resolve_without_landing(affiliate_link: str, timeout: int, retries: int) -> str:
    """ไล่ redirect ทีละ hop และหยุดทันทีที่ URL มี item_id หรือเป็นหน้า login
    ไม่โหลดหน้าสินค้าปลายทาง เพื่อลด self-click ที่ไปโผล่ใน Shopee click report
    """
    url = affiliate_link
    for _ in range(MAX_HOPS):
        if extract_item_id_from_url(url) or _is_login_challenge(url):
            return url
        last_exc: Exception | None = None
        for attempt in range(retries + 1):
            try:
                nxt = _next_hop(url, timeout)
                last_exc = None
                break
            except urllib.error.HTTPError as e:
                if e.code < 500:
                    raise
                last_exc = e
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last_exc = e
            if attempt < retries:
                time.sleep(1)
        if last_exc is not None:
            raise last_exc
        if not nxt:
            return url
        url = nxt
    return url


def check_link(
    affiliate_link: str,
    expected_item_id: str,
    timeout: int = 15,
    retries: int = 2,
) -> LinkCheckResult:
    """ตรวจว่า affiliate link redirect ไปที่ item_id ที่คาดไว้ โดยไม่โหลดหน้าสินค้าปลายทาง
    - retries: จำนวนครั้งลองซ้ำสำหรับ transient errors ต่อ hop (default 2, รวมครั้งแรก = 3)
    """

    checked_at = _now().isoformat()  # ตั้งตอนตรวจจริงเท่านั้น (link ว่างไม่ถือว่าตรวจ)

    def _fail(error: str, kind: ErrorKind, final_url: str = "") -> LinkCheckResult:
        return LinkCheckResult(
            affiliate_link=affiliate_link,
            expected_item_id=expected_item_id,
            final_url=final_url,
            matched=False,
            found_item_id="",
            error=error,
            error_kind=kind,
            checked_at="" if not affiliate_link else checked_at,
        )

    if not affiliate_link:
        return _fail("empty link", ErrorKind.INVALID)

    try:
        final_url = _resolve_without_landing(affiliate_link, timeout, retries)
    except urllib.error.HTTPError as e:
        kind = ErrorKind.INVALID if e.code < 500 else ErrorKind.TRANSIENT
        return _fail(str(e), kind)
    except Exception as e:  # network/timeout/อื่นๆ
        return _fail(str(e), ErrorKind.TRANSIENT)

    if _is_login_challenge(final_url):
        return _fail("redirect to login/passport", ErrorKind.LOGIN_CHALLENGE, final_url)

    found_id = extract_item_id_from_url(final_url)
    matched = bool(found_id and found_id == str(expected_item_id))
    return LinkCheckResult(
        affiliate_link=affiliate_link,
        expected_item_id=expected_item_id,
        final_url=final_url,
        matched=matched,
        found_item_id=found_id,
        error="" if matched else f"item_id mismatch: found {found_id!r} expected {expected_item_id!r}",
        error_kind=ErrorKind.NONE if matched else ErrorKind.INVALID,
        checked_at=checked_at,
    )


# ---------------------------------------------------------------------------
# Verify cache — ตรวจแต่ละ link ที่ผ่านแล้วแค่ครั้งเดียว (ทุกครั้งที่ตรวจ = 1 click ใน report)
# ---------------------------------------------------------------------------

VERIFY_CACHE_PATH = Path(__file__).resolve().parent.parent / "output" / "link_verify_cache.json"


def _load_verify_cache() -> dict[str, dict]:
    try:
        return json.loads(VERIFY_CACHE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _save_verify_cache(cache: dict[str, dict]) -> None:
    VERIFY_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    VERIFY_CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def _cached_result(
    cache: dict[str, dict], link: str, item_id: str, today: date | None = None
) -> LinkCheckResult | None:
    """คืนผลจาก cache เฉพาะที่ matched, item_id ตรงกัน และตรวจจริงเมื่อวันนี้ (Asia/Bangkok)
    ข้ามวัน/ไม่มี timestamp = None → ต้องตรวจใหม่ ห้ามใช้ผลเก่าแทน; checked_at เดิมถูกคืนตามจริง"""
    entry = cache.get(link)
    if not entry or not entry.get("matched") or str(entry.get("expected_item_id")) != str(item_id):
        return None
    if not _same_bangkok_day(entry.get("checked_at", ""), today or _now().date()):
        return None
    return LinkCheckResult(
        affiliate_link=link,
        expected_item_id=str(item_id),
        final_url=entry.get("final_url", ""),
        matched=True,
        found_item_id=entry.get("found_item_id", ""),
        error="",
        error_kind=ErrorKind.NONE,
        checked_at=str(entry["checked_at"]),
    )


def check_links_parallel(
    links: list[tuple[str, str]], max_workers: int = 5, use_cache: bool = True
) -> list[LinkCheckResult]:
    """ตรวจหลาย link พร้อมกัน — input: [(affiliate_link, expected_item_id), ...]
    use_cache=True: link ที่ matched และตรวจเมื่อวันนี้ (Bangkok) ไม่ยิงซ้ำ ข้ามวันตรวจใหม่ และบันทึกผล matched ใหม่ลง cache
    """
    results: list[LinkCheckResult | None] = [None] * len(links)
    cache = _load_verify_cache() if use_cache else {}
    pending: list[tuple[int, str, str]] = []
    for index, (link, item_id) in enumerate(links):
        hit = _cached_result(cache, link, item_id) if use_cache else None
        if hit is not None:
            results[index] = hit
        else:
            pending.append((index, link, item_id))

    if pending:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {pool.submit(check_link, link, item_id): index for index, link, item_id in pending}
            for future in as_completed(futures):
                results[futures[future]] = future.result()

    if use_cache:
        changed = False
        for index, _link, _item_id in pending:
            r = results[index]
            if r is not None and r.matched:
                cache[r.affiliate_link] = r.to_dict()
                changed = True
        if changed:
            _save_verify_cache(cache)
    return [result for result in results if result is not None]


def check_package_dir(package_dir: Path) -> LinkCheckResult:
    """ตรวจ affiliate link จาก product.json ใน package directory"""
    product_json = package_dir / "product.json"
    if not product_json.exists():
        return LinkCheckResult("", "", "", False, "", f"no product.json in {package_dir}")

    data = json.loads(product_json.read_text(encoding="utf-8"))
    link = data.get("affiliate_link", "")
    item_id = str(data.get("item_id", ""))
    # ถ้า product.json มีผลที่ matched กับ link เดิม และตรวจเมื่อวันนี้ ไม่ต้องยิงซ้ำ (ข้ามวัน -> ตรวจใหม่)
    prev = data.get("affiliate_link_destination_check")
    if isinstance(prev, dict) and prev.get("matched") and prev.get("affiliate_link") == link:
        hit = _cached_result({link: prev}, link, item_id)
        if hit is not None:
            return hit
    return check_links_parallel([(link, item_id)])[0]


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
