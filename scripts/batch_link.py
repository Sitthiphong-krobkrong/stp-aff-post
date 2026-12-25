#!/usr/bin/env python3
"""
Batch generate Shopee Affiliate short links via GraphQL API.

Usage:
  python3 scripts/batch_link.py \
    --items "26770543853,7531311125,23315758815" \
    --date 20261213 \
    --cookie-file .shopee_session.json

  # With explicit shop IDs (faster, skips file lookup):
  python3 scripts/batch_link.py \
    --items "26770543853:1009684513,7531311125:987654321" \
    --date 20261213 \
    --cookie-file .shopee_session.json

Cookie file format: JSON dict of cookie name -> value
  Export from Chrome DevTools: Application > Cookies > affiliate.shopee.co.th
  Required keys: SPC_F, SPC_U, SPC_STK, CTOKEN, csrftoken (at minimum)

Output: JSON mapping item_id -> short_link (stdout)
"""

import argparse
import json
import sys
from pathlib import Path

try:
    import requests
except ImportError:
    print("ERROR: requests not installed. Run: pip3 install requests", file=sys.stderr)
    sys.exit(1)

GQL_URL = "https://affiliate.shopee.co.th/api/v3/gql?q=productOfferLinks"

GQL_QUERY = (
    "\n      query batchGetProductOfferLink (\n"
    "        $sourceCaller: SourceCaller!\n"
    "        $productOfferLinkParams: [ProductOfferLinkParam!]!\n"
    "        $advancedLinkParams: AdvancedLinkParams\n"
    "      ){\n"
    "        productOfferLinks(\n"
    "          productOfferLinkParams: $productOfferLinkParams,\n"
    "          sourceCaller: $sourceCaller,\n"
    "          advancedLinkParams: $advancedLinkParams\n"
    "        ) {\n"
    "          itemId\n"
    "          shopId\n"
    "          productOfferLink\n"
    "        }\n"
    "      }\n      "
)


def find_product_info(item_id: str, candidates_root: Path) -> tuple[str | None, str | None]:
    """Look up (shop_id, product_type) from product.json files in candidates directory."""
    for product_json in candidates_root.rglob("product.json"):
        try:
            data = json.loads(product_json.read_text())
            if str(data.get("item_id")) == item_id:
                sid = data.get("shop_id")
                name = data.get("name") or data.get("product_name") or ""
                # ไม่มี product_type → infer family จากชื่อ เพื่อให้ Sub_id2 เป็นชื่อประเภท ไม่ใช่ item_id ซ้ำ
                from scripts.product_type import type_key
                ptype = type_key(str(data.get("product_type") or ""), str(name))
                return (str(sid) if sid else None), (ptype or None)
        except Exception:
            continue
    return None, None


def parse_items(items_str: str) -> list[tuple[str, str | None]]:
    """Parse 'item_id' or 'item_id:shop_id' entries from comma-separated string."""
    result = []
    for part in items_str.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            item_id, shop_id = part.split(":", 1)
            result.append((item_id.strip(), shop_id.strip()))
        else:
            result.append((part, None))
    return result


def generate_link(
    session: requests.Session,
    headers: dict,
    item_id: str,
    shop_id: str,
    sub_id_1: str,
    sub_id_2: str,
    sub_id_3: str = "",
    sub_id_4: str = "",
) -> str:
    """Call the GQL endpoint for a single item. Returns short link or error string."""
    shop_id_val: int | str = int(shop_id) if shop_id.isdigit() else (shop_id or "")
    body = {
        "operationName": "batchGetProductOfferLink",
        "query": GQL_QUERY,
        "variables": {
            "productOfferLinkParams": [
                {"itemId": item_id, "shopId": shop_id_val, "trace": ""}
            ],
            "sourceCaller": "WEB_SITE_CALLER",
            "advancedLinkParams": {
                "subId1": sub_id_1,
                "subId2": sub_id_2,
                "subId3": sub_id_3,
                "subId4": sub_id_4,
                "subId5": "",
            },
        },
    }
    resp = session.post(GQL_URL, json=body, headers=headers, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    links = data.get("data", {}).get("productOfferLinks", [])
    if links and links[0].get("productOfferLink"):
        return links[0]["productOfferLink"]
    return f"ERROR: {json.dumps(data)}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch generate Shopee Affiliate short links")
    parser.add_argument("--items", required=True,
                        help="Comma-separated item IDs, optionally with :shop_id")
    parser.add_argument("--date", required=True,
                        help="Post date YYYYMMDD used in sub_id_4 (e.g. 20261213)")
    parser.add_argument("--cookie-file", required=True,
                        help="JSON file with cookie name->value pairs")
    parser.add_argument("--sub-id-1", default="STPPicks",
                        help="Sub ID 1 campaign prefix (default: STPPicks)")
    parser.add_argument("--candidates-root", default="output/research/02-candidates",
                        help="Root dir to search product.json for shop_id/product_type lookup")
    args = parser.parse_args()

    # Load cookies
    cookie_path = Path(args.cookie_file)
    if not cookie_path.exists():
        print(f"ERROR: Cookie file not found: {cookie_path}", file=sys.stderr)
        sys.exit(1)
    cookies: dict = json.loads(cookie_path.read_text())

    # Parse items
    items = parse_items(args.items)
    if not items:
        print("ERROR: --items is empty", file=sys.stderr)
        sys.exit(1)

    candidates_root = Path(args.candidates_root)

    # Resolve shop IDs and product types
    resolved: list[tuple[str, str, str]] = []  # (item_id, shop_id, product_type)
    for item_id, shop_id in items:
        shop_id_found, product_type = find_product_info(item_id, candidates_root)
        if not shop_id:
            shop_id = shop_id_found or ""
            if not shop_id:
                print(f"WARNING: shop_id not found for {item_id}", file=sys.stderr)
        if not product_type:
            print(f"WARNING: product_type not found for {item_id}", file=sys.stderr)
        resolved.append((item_id, shop_id, product_type or ""))

    # HTTP session with cookies
    session = requests.Session()
    session.cookies.update(cookies)
    headers = {
        "Content-Type": "application/json",
        "Referer": "https://affiliate.shopee.co.th/offer/product_offer",
        "x-csrftoken": cookies.get("csrftoken", ""),
    }

    # Generate one link per item (separate calls for unique sub_ids per item)
    # Format: sub1=STPPicks | sub2=ProductSlug | sub3=item_id | sub4=FB{date}
    from datetime import date as _date

    from scripts.sub_id import generate_sub_id_fields
    post_date = _date(int(args.date[:4]), int(args.date[4:6]), int(args.date[6:8]))

    results: dict[str, str] = {}
    for item_id, shop_id, product_type in resolved:
        s1, s2, s3, s4 = generate_sub_id_fields(
            product_type or item_id, item_id, post_date=post_date
        )
        print(
            f"  Generating link for {item_id} ({s2}) sub={s1}-{s2}-{s3}-{s4} ...",
            file=sys.stderr,
        )
        link = generate_link(session, headers, item_id, shop_id, s1, s2, s3, s4)
        results[item_id] = link
        status = "OK" if link.startswith("https://") else "FAIL"
        print(f"  [{status}] {item_id} -> {link}", file=sys.stderr)

    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
