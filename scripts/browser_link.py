"""
browser_link — สร้าง affiliate link + Sub ID ผ่าน Chrome ที่ STP login อยู่ (console snippet)

ทำไมไม่ยิงตรง: GraphQL ด้วย requests โดน 403 error 90309999 และ headless browser ถูกส่งไปหน้า
/verify/traffic (ระบบตรวจ bot ของ Shopee) — โปรเจกต์นี้ไม่หลบระบบตรวจ bot
ทางที่ใช้: script สร้าง JS snippet → STP paste ใน DevTools Console ของ affiliate.shopee.co.th (session จริง)
→ ได้ไฟล์ links-<date>.json ใน Downloads → ใส่ link ใน product.json แล้ว verify ด้วย verify_link.py

ทางระยะยาว: Shopee Affiliate Open API (generateShortLink + subIds) — ต้องขอ AppID/Secret จาก Shopee

Usage:
    python3 scripts/browser_link.py --item 23315758815:930795898:bathroom_deodorizer --date 2026-12-14 --out snippet.js
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.batch_link import GQL_QUERY, GQL_URL
from scripts.sub_id import generate_sub_id_fields

_SNIPPET = """// STP Picks v2: paste ใน DevTools Console บน https://affiliate.shopee.co.th (login แล้ว)
(async () => {
  const items = __ITEMS__;
  const csrf = (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || '';
  const out = {};
  for (const it of items) {
    try {
      const r = await fetch('__URL__', {method: 'POST', credentials: 'include',
        headers: {'Content-Type': 'application/json', 'x-csrftoken': csrf}, body: JSON.stringify(it.body)});
      const raw = await r.text();
      let j = null; try { j = JSON.parse(raw); } catch (e) {}
      const l = (((j || {}).data || {}).productOfferLinks || [])[0];
      const link = (l && l.productOfferLink) || null;
      // v2: เก็บ response ตอนไม่ได้ link เพื่อ debug (response ไม่มี cookie)
      out[it.item_id] = {link, sub_id: it.sub_id, status: r.status, csrf_found: !!csrf,
                         debug: link ? undefined : raw.slice(0, 800)};
    } catch (e) { out[it.item_id] = {link: null, sub_id: it.sub_id, error: String(e)}; }
  }
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 2)], {type: 'application/json'}));
  a.download = '__FILE__'; document.body.appendChild(a); a.click(); a.remove();
  console.log('STP Picks links:', out);
})();
"""


def build_body(item_id: str, shop_id: str, fields: tuple[str, str, str, str]) -> dict:
    """GraphQL body เดียวกับ batch_link.generate_link (query อยู่ที่ batch_link ที่เดียว)"""
    return {
        "operationName": "batchGetProductOfferLink",
        "query": GQL_QUERY,
        "variables": {
            "productOfferLinkParams": [{"itemId": item_id, "shopId": int(shop_id) if shop_id.isdigit() else shop_id,
                                        "trace": ""}],
            "sourceCaller": "WEB_SITE_CALLER",
            "advancedLinkParams": {"subId1": fields[0], "subId2": fields[1], "subId3": fields[2],
                                   "subId4": fields[3], "subId5": ""},
        },
    }


def build_snippet(items: list[tuple[str, str, str]], post_date: date) -> str:
    """items = [(item_id, shop_id, product_type)] → JS snippet (ไม่มี cookie/secret ฝังในไฟล์)"""
    payload = []
    for item_id, shop_id, ptype in items:
        fields = generate_sub_id_fields(ptype or item_id, item_id, post_date=post_date)
        payload.append({"item_id": item_id, "sub_id": "-".join(fields), "body": build_body(item_id, shop_id, fields)})
    return (_SNIPPET.replace("__ITEMS__", json.dumps(payload, ensure_ascii=False))
            .replace("__URL__", GQL_URL)
            .replace("__FILE__", f"links-{post_date.isoformat()}.json"))


def _is_video(sub_id: str) -> bool:
    from scripts.ab_variant import VIDEO, parse_variant
    return parse_variant(sub_id) == VIDEO


def _apply_video_link(pkg: Path, product: dict, entry: dict | None, verify) -> str | None:
    """ลิงก์ Reels (-V) เก็บแยกใน product.json (video_affiliate_link/video_sub_id)
    ห้ามทับ affiliate_link/sub_id/ab_variant ของโพสต์รูป และไม่แตะ post.json"""
    if not entry:
        return None
    link = entry.get("link") or ""
    if not link.startswith("https://s.shopee.co.th/"):
        return "no_video_link" if not link else "not_short_link"
    if not _is_video(entry.get("sub_id", "")):
        return "sub_id_not_video"
    res = verify([(link, str(product["item_id"]))])
    if not res or not res[0].matched:
        return "verify_failed"
    product["video_affiliate_link"] = link
    product["video_sub_id"] = entry["sub_id"]
    (pkg / "product.json").write_text(json.dumps(product, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return "ok"


def apply_links(links_path: Path, packages: list[Path], verify=None, video_only: set[str] | None = None) -> dict:
    """ใส่ link จาก links-<date>.json ลง product.json ของ package ที่ item_id ตรงกัน (verify redirect ก่อน)
    แล้ว lint-caption --sync จะแก้บรรทัดพิกัดให้เอง"""
    if verify is None:
        from scripts.verify_link import check_links_parallel as verify
    links = json.loads(links_path.read_text(encoding="utf-8"))
    if "products" in links:  # ไฟล์จาก offer_snippet: link อยู่ใต้ key "links"
        links = links.get("links") or {}
    out: dict[str, str] = {}
    for pkg in packages:
        pf = pkg / "product.json"
        product = json.loads(pf.read_text(encoding="utf-8"))
        vres = _apply_video_link(pkg, product, links.get(f"{product.get('item_id')}:V"), verify)
        if vres:
            out[f"{pkg.name}#V"] = vres
        entry = links.get(str(product.get("item_id")))
        if pkg.name in (video_only or set()):
            continue  # pack ที่ตั้งเวลาไปแล้ว: แตะได้เฉพาะลิงก์ -V ห้ามเปลี่ยนลิงก์โพสต์รูปที่ขึ้นแล้ว
        if entry and entry.get("sub_id") and _is_video(entry["sub_id"]):
            entry = None  # ลิงก์ -V ห้ามเข้าช่องโพสต์รูป
        if not entry or not entry.get("link"):
            out[pkg.name] = "no_link_in_file"
            continue
        link = entry["link"]
        if not link.startswith("https://s.shopee.co.th/"):
            out[pkg.name] = "not_short_link"
            continue
        res = verify([(link, str(product["item_id"]))])
        if not res or not res[0].matched:
            out[pkg.name] = "verify_failed"
            continue
        product["affiliate_link"] = link
        product["affiliate_link_status"] = "sub_id_link_ok"
        product["affiliate_link_destination_check"] = res[0].to_dict()
        if entry.get("sub_id"):
            product["sub_id"] = entry["sub_id"]
            from scripts.ab_variant import parse_variant, record_variant
            variant = parse_variant(entry["sub_id"])
            if variant:
                product["ab_variant"] = variant
                record_variant(str(product["item_id"]), variant)
        pf.write_text(json.dumps(product, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        post = pkg / "post.json"
        if post.exists():
            pd = json.loads(post.read_text(encoding="utf-8"))
            pd["affiliate_link"] = link
            post.write_text(json.dumps(pd, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        out[pkg.name] = "ok"
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a DevTools console snippet that creates Sub ID links")
    parser.add_argument("--item", nargs="+", help="item_id:shop_id:product_type")
    parser.add_argument("--date", help="วันโพสต์ YYYY-MM-DD (Sub_id4)")
    parser.add_argument("--out", help="เขียน snippet ลงไฟล์ (default: stdout)")
    parser.add_argument("--apply", help="links-<date>.json ที่ได้จาก snippet → ใส่ลง product.json")
    parser.add_argument("--package", nargs="+", help="package dir(s) สำหรับ --apply")
    args = parser.parse_args()
    if args.apply:
        print(json.dumps(apply_links(Path(args.apply), [Path(x) for x in args.package or []]),
                         ensure_ascii=False, indent=2))
        return 0
    if not args.item or not args.date:
        parser.error("ต้องมี --item และ --date (หรือใช้ --apply)")
    items = []
    for spec in args.item:
        parts = (spec.split(":") + ["", ""])[:3]
        items.append((parts[0], parts[1], parts[2]))
    js = build_snippet(items, date.fromisoformat(args.date))
    if args.out:
        Path(args.out).write_text(js, encoding="utf-8")
        print(args.out)
    else:
        print(js)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
