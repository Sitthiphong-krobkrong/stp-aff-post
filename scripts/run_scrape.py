"""
Shopee affiliate scrape — orchestration script
Claude Code เรียก script นี้เพื่อ run full scrape flow ผ่าน Chrome MCP

Usage (จาก Claude Code):
    python scripts/run_scrape.py [--batch-name NAME]

Flow:
    1. เปิด Chrome MCP ไปที่ Shopee affiliate dashboard
    2. อ่าน product listings จากหน้า dashboard
    3. Extract ข้อมูล: name, shop, images, link, commission, sales
    4. Save products JSON + download reference images
"""

import argparse
import sys
from pathlib import Path

# เพิ่ม project root เข้า path เพื่อ import scripts module
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.db.sqlite_repo import SQLiteProductRepository
from scripts.scrape import (
    Product,
    download_images,
    latest_scrape,
    load_products,
    save_products,
)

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
   - affiliate_link: link affiliate (กดปุ่ม copy/generate ถ้าจำเป็น)
   - image_urls: URL รูปสินค้า
   - commission_rate: อัตราค่าคอม (%)
   - sales_count: ยอดขาย/ยอด order
   - category: หมวดหมู่
   - item_id: product ID
   - price_range: ช่วงราคา (reference เท่านั้น ไม่โพสต์)

4. SAVE
   - สร้าง Product objects จากข้อมูลที่ extract ได้
   - เรียก save_products() เพื่อบันทึก JSON
   - เรียก download_images() เพื่อดาวน์โหลดรูป reference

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


def main():
    parser = argparse.ArgumentParser(description="Shopee affiliate scrape orchestration")
    parser.add_argument("--steps", action="store_true", help="แสดง scrape steps")
    parser.add_argument("--latest", action="store_true", help="แสดง scrape ล่าสุด")
    parser.add_argument("--batches", action="store_true", help="แสดง list ทุก batch")
    parser.add_argument("--stats", action="store_true", help="แสดง top posts performance")
    parser.add_argument("--batch-name", default="", help="ชื่อ batch สำหรับ save")
    args = parser.parse_args()

    if args.steps:
        print_steps()
    elif args.latest:
        show_latest()
    elif args.batches:
        show_batches()
    elif args.stats:
        show_stats()
    else:
        print_steps()
        print("---")
        print("Claude Code: ใช้ Chrome MCP ทำตาม steps ด้านบน")
        print("แล้วเรียก repo.save_batch() เพื่อบันทึกผลลัพธ์")


if __name__ == "__main__":
    main()
