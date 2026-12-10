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

_SNIPPET = """// STP Picks: paste ใน DevTools Console บน https://affiliate.shopee.co.th (login แล้ว)
(async () => {
  const items = __ITEMS__;
  const csrf = (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || '';
  const out = {};
  for (const it of items) {
    try {
      const r = await fetch('__URL__', {method: 'POST', credentials: 'include',
        headers: {'Content-Type': 'application/json', 'x-csrftoken': csrf}, body: JSON.stringify(it.body)});
      const j = await r.json();
      const l = (((j || {}).data || {}).productOfferLinks || [])[0];
      out[it.item_id] = {link: (l && l.productOfferLink) || null, sub_id: it.sub_id, status: r.status};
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a DevTools console snippet that creates Sub ID links")
    parser.add_argument("--item", required=True, nargs="+", help="item_id:shop_id:product_type")
    parser.add_argument("--date", required=True, help="วันโพสต์ YYYY-MM-DD (Sub_id4)")
    parser.add_argument("--out", help="เขียน snippet ลงไฟล์ (default: stdout)")
    args = parser.parse_args()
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
