"""
Shopee affiliate scrape — orchestration script

Usage:
    python scripts/run_scrape.py --import FILE.json   # import JSON จาก bookmarklet
    python scripts/run_scrape.py --latest              # แสดง scrape ล่าสุด
    python scripts/run_scrape.py --batches             # list ทุก batch
    python scripts/run_scrape.py --stats               # top posts performance

Scrape flow:
    1. เปิด Chrome → ไป affiliate.shopee.co.th/offer/product-link
    2. เปิด DevTools console (F12) → paste bookmarklet.js → Enter
    3. JSON file จะ download → import ด้วย --import
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.db.sqlite_repo import SQLiteProductRepository
from scripts.scrape import Product

# ---------------------------------------------------------------------------
# Chrome MCP navigation steps
# Claude Code จะเรียก Chrome MCP ตาม steps เหล่านี้
# ---------------------------------------------------------------------------

DASHBOARD_URL = "https://affiliate.shopee.co.th"

SCRAPE_STEPS = """
=== Shopee Affiliate Scrape Steps (Chrome MCP) ===

1. NAVIGATE
   - เปิด Chrome ไปที่ {url}
   - รอ page load เสร็จ ตรวจว่า login แล้ว
   - ถ้ายังไม่ login → แจ้ง user ให้ login ก่อน แล้วลองใหม่

2. GO TO PRODUCT LIST
   - ไปที่หน้า product/offer list
   - URL ปกติ: /offer/product-link หรือ /offer/shop-link
   - รอ table/list load เสร็จ

3. EXTRACT PRODUCTS
   สำหรับแต่ละสินค้าใน list ดึง:
   - name: ชื่อสินค้า
   - shop_name: ชื่อร้าน
   - affiliate_link: link ที่มีไว้เปิดดูสินค้า/อ้างอิงระหว่างคัดเลือก; ตอนทำโพสต์ต้องสร้าง affiliate link ใหม่พร้อม Sub ID
   - image_urls: URL รูปสินค้า (เก็บเป็นข้อมูลอ้างอิง ยังไม่ดาวน์โหลด)
   - commission_rate: อัตราค่าคอม (%)
   - sales_count: ยอดขาย/ยอด order
   - category: หมวดหมู่
   - item_id: product ID
   - price_range: ช่วงราคา (reference เท่านั้น ไม่โพสต์)

4. SAVE AS RESEARCH
   - สร้าง Product objects จากข้อมูลที่ extract ได้
   - บันทึกข้อมูลลง batch ใน SQLite และเก็บ JSON ไว้ใน output/research/
   - อย่าสร้างโฟลเดอร์รายสินค้าและยังไม่ดาวน์โหลดรูป
   - เก็บข้อมูล/รูปอ้างอิงใน output/research/candidates/YYYY-MM-dd/<item-id>-<product>/ ตามวันที่ค้นข้อมูล (Asia/Bangkok) ระหว่างคัดเลือก; เมื่อกำหนดวันและเวลาโพสต์และผ่าน QA แล้วจึงสร้าง output/ready-to-post/YYYY-MM-dd_HHmm-<product>/

5. SUMMARY
   - แสดงจำนวนสินค้าที่ scrape ได้
   - แสดง top สินค้าตาม commission / sales
   - พร้อมส่งต่อให้ SELECT step
""".format(url=DASHBOARD_URL)


def print_steps():
    """แสดง steps สำหรับ Chrome MCP scraping"""
    print(SCRAPE_STEPS)


def show_latest():
    """แสดงข้อมูล scrape ล่าสุด (ดึงจาก DB)"""
    repo = SQLiteProductRepository()
    result = repo.latest_batch()
    if result is None:
        print("ยังไม่มีข้อมูล scrape — ต้องรัน scrape ก่อน")
        repo.close()
        return

    batch_id, products = result
    print(f"Batch ID: {batch_id}")
    print(f"จำนวนสินค้า: {len(products)}")
    print()

    by_commission = sorted(products, key=lambda p: p.commission_rate or 0, reverse=True)
    print("Top 5 by commission:")
    for i, p in enumerate(by_commission[:5], 1):
        comm = f"{p.commission_rate}%" if p.commission_rate else "N/A"
        sales = p.sales_count if p.sales_count else "N/A"
        print(f"  {i}. {p.name[:50]} | commission: {comm} | sales: {sales}")

    repo.close()


def show_batches():
    """แสดง list ทุก batch"""
    repo = SQLiteProductRepository()
    batches = repo.list_batches()
    if not batches:
        print("ยังไม่มี batch")
        repo.close()
        return

    print(f"{'ID':>4}  {'Name':<20}  {'Count':>5}  {'Scraped At'}")
    print("-" * 60)
    for b in batches:
        print(f"{b['id']:>4}  {b['name']:<20}  {b['product_count']:>5}  {b['scraped_at'][:19]}")

    repo.close()


def show_stats():
    """แสดง top posts by performance"""
    repo = SQLiteProductRepository()
    top = repo.top_posts(order_by="clicks", limit=10)
    if not top:
        print("ยังไม่มีข้อมูลโพสต์/สถิติ")
        repo.close()
        return

    print(f"{'#':>3}  {'Product':<30}  {'Clicks':>6}  {'Orders':>6}  {'Commission':>10}  {'Status'}")
    print("-" * 85)
    for i, row in enumerate(top, 1):
        print(
            f"{i:>3}  {row['product_name'][:30]:<30}  "
            f"{row['clicks']:>6}  {row['orders']:>6}  "
            f"{row['commission']:>10.2f}  {row['status']}"
        )

    repo.close()


def import_json(file_path: str, batch_name: str = ""):
    """Import JSON ที่ได้จาก bookmarklet → save เข้า DB"""
    path = Path(file_path)
    if not path.exists():
        # ลองหาใน Downloads folder
        downloads = Path.home() / "Downloads" / file_path
        if downloads.exists():
            path = downloads
        else:
            print(f"ไม่พบไฟล์: {file_path}")
            print(f"ลองหาใน Downloads: {downloads} — ก็ไม่เจอ")
            return

    with open(path) as f:
        data = json.load(f)

    raw_products = data.get("products", [])
    if not raw_products:
        print("ไม่พบสินค้าใน JSON file")
        return

    # แปลงเป็น Product objects
    now = datetime.now().isoformat()
    products = []
    for i, p in enumerate(raw_products):
        item_id = p.get("item_id", "") or f"scraped-{i}"
        products.append(Product(
            name=p.get("name", ""),
            shop_name=p.get("shop_name", ""),
            affiliate_link=p.get("affiliate_link", ""),
            image_urls=p.get("image_urls", []),
            commission_rate=p.get("commission_rate"),
            sales_count=p.get("sales_count"),
            category=p.get("category", ""),
            item_id=item_id,
            price_range=p.get("price_range", ""),
            scraped_at=now,
        ))

    # filter สินค้าที่มีชื่อจริง (ไม่ใช่ help/footer links)
    skip_keywords = ["ช่วยเหลือ", "นโยบาย", "Help Centre", "เงื่อนไข", "ติดต่อ"]
    filtered = [
        p for p in products
        if p.name and len(p.name) > 3
        and not any(kw in p.name for kw in skip_keywords)
    ]

    if not filtered:
        print(f"หลัง filter เหลือ 0 สินค้า (จาก {len(products)} รายการ)")
        return

    # Save เข้า DB
    if not batch_name:
        batch_name = f"scrape-{datetime.now().strftime('%Y%m%d-%H%M')}"

    repo = SQLiteProductRepository()
    batch_id = repo.save_batch(filtered, batch_name=batch_name)
    print(f"Import สำเร็จ: {len(filtered)} สินค้า → Batch #{batch_id} ({batch_name})")

    # แสดง top 5
    by_comm = sorted(filtered, key=lambda p: p.commission_rate or 0, reverse=True)
    print("\nTop 5 by commission:")
    for i, p in enumerate(by_comm[:5], 1):
        comm = f"{p.commission_rate}%" if p.commission_rate else "N/A"
        print(f"  {i}. {p.name[:50]} | commission: {comm}")

    # Save raw research JSON outside post-package directories.
    scrape_dir = Path(__file__).resolve().parent.parent / "output" / "research" / "imports"
    scrape_dir.mkdir(parents=True, exist_ok=True)
    backup = scrape_dir / path.name
    if path.resolve() != backup.resolve():
        import shutil
        shutil.copy2(path, backup)
        print(f"\nJSON backup: {backup}")

    repo.close()


def main():
    parser = argparse.ArgumentParser(description="Shopee affiliate scrape")
    parser.add_argument("--import", dest="import_file", help="Import JSON จาก bookmarklet")
    parser.add_argument("--latest", action="store_true", help="แสดง scrape ล่าสุด")
    parser.add_argument("--batches", action="store_true", help="แสดง list ทุก batch")
    parser.add_argument("--stats", action="store_true", help="แสดง top posts performance")
    parser.add_argument("--steps", action="store_true", help="แสดง scrape steps")
    parser.add_argument("--batch-name", default="", help="ชื่อ batch สำหรับ save")
    args = parser.parse_args()

    if args.import_file:
        import_json(args.import_file, args.batch_name)
    elif args.latest:
        show_latest()
    elif args.batches:
        show_batches()
    elif args.stats:
        show_stats()
    elif args.steps:
        print_steps()
    else:
        print("Usage:")
        print("  1. เปิด Chrome → affiliate.shopee.co.th/offer/product-link")
        print("  2. F12 → Console → paste scripts/bookmarklet.js → Enter")
        print("  3. JSON download แล้ว → import:")
        print("     python scripts/run_scrape.py --import ~/Downloads/shopee-scrape-*.json")
        print("")
        print("Commands:")
        print("  --import FILE   Import JSON จาก bookmarklet")
        print("  --latest        แสดง scrape ล่าสุด")
        print("  --batches       แสดง list ทุก batch")
        print("  --stats         Top posts performance")


if __name__ == "__main__":
    main()
