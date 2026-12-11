"""
Shopee affiliate scrape — orchestration script

Usage:
    python scripts/run_scrape.py --import FILE.json   # import JSON จาก bookmarklet
    python scripts/run_scrape.py --latest              # แสดง scrape ล่าสุด
    python scripts/run_scrape.py --batches             # list ทุก batch
    python scripts/run_scrape.py --stats               # top posts performance

Scrape flow:
    1. เริ่มจาก pipeline status, DB และ research files
    2. ถ้าต้องตรวจสด ใช้ authenticated Affiliate session แบบ headless/background เท่านั้น
    3. ถ้าเข้าถึง session ไม่ได้ ให้บันทึก blocked; --import ใช้กับ JSON ที่มีอยู่แล้ว
"""

import argparse
import json
import sys
from zoneinfo import ZoneInfo
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.db.sqlite_repo import SQLiteProductRepository
from scripts.scrape import Product

# ---------------------------------------------------------------------------
# Background-only research steps for Claude and Codex
# ---------------------------------------------------------------------------

DASHBOARD_URL = "https://affiliate.shopee.co.th"

SCRAPE_STEPS = """
=== Shopee Affiliate Research Steps (background only) ===

1. CHECK LOCAL STATE
   - รัน python3 scripts/pipeline.py status แล้วอ่าน DB/output/research/
   - ใช้ข้อมูลเดิมโดยระบุวันที่ หากยังไม่ได้ตรวจสด

2. ACCESS AFFILIATE IN BACKGROUND
   - ใช้เฉพาะ browser headless/background ที่ยืนยันโปรไฟล์ Affiliate แล้ว
   - ห้ามเปิดหรือสลับหน้าต่าง/แท็บเว็บบนจอ STP
   - ถ้า session ใช้เบื้องหลังไม่ได้ ให้บันทึก blocked และหยุดขั้นตรวจสด

3. EXTRACT PRODUCTS
   สำหรับแต่ละสินค้าใน list ดึง:
   - name: ชื่อสินค้า
   - shop_name: ชื่อร้าน
   - affiliate_link: link ที่มีไว้เปิดดูสินค้า/อ้างอิงระหว่างคัดเลือก; ตอนทำโพสต์ต้องสร้าง affiliate link ใหม่พร้อม Sub ID
   - image_urls: URL รูปสินค้า; ดาวน์โหลดไฟล์จาก exact-item listing ก่อนสร้าง candidate
   - commission_rate: อัตราค่าคอมที่มีป้าย `อัตราค่าคอมมิชชัน` (ห้ามใช้ `% ลด`)
   - sales_count: ยอดขาย/ยอด order
   - category: หมวดหมู่
   - item_id: product ID
   - price_range: ช่วงราคา (reference เท่านั้น ไม่โพสต์)

4. SAVE AS RESEARCH
   - สร้าง Product objects จากข้อมูลที่ extract ได้
   - บันทึกข้อมูลลง batch ใน SQLite และเก็บ JSON ไว้ใน output/research/
   - เก็บ raw lead ใน output/research/01-scrapes/ ก่อน; สร้าง candidate เฉพาะเมื่อมีรูป exact-item listing ใน original/ และข้อมูลที่ต้องใช้ครบ
   - candidate ใช้ output/research/02-candidates/YYYY-MM-dd/<item-id>-<product>/ ตามวันโพสต์เป้าหมาย (Asia/Bangkok)
   - package ที่ยังมี QA gate อยู่ใช้ output/research/03-qa-pending/; ผ่านครบแล้วจึงย้าย ready-to-post/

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
    now = datetime.now(ZoneInfo("Asia/Bangkok")).replace(tzinfo=None).isoformat()
    products = []
    for i, p in enumerate(raw_products):
        item_id = p.get("item_id", "") or f"scraped-{i}"
        products.append(Product(
            name=p.get("name", ""),
            shop_name=p.get("shop_name", ""),
            affiliate_link=p.get("affiliate_link", ""),
            image_urls=p.get("image_urls", []),
            commission_rate=p.get("commission_rate") or None,  # 0 = API ไม่ได้ส่งค่า ไม่ใช่ 0%
            sales_count=p.get("sales_count"),
            category=p.get("category", ""),
            item_id=item_id,
            price_range=p.get("price_range", ""),
            rating=p.get("rating"),
            review_count=p.get("review_count"),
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
        batch_name = f"scrape-{datetime.now(ZoneInfo("Asia/Bangkok")).replace(tzinfo=None).strftime('%Y%m%d-%H%M')}"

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
    parser.add_argument("--import-latest", action="store_true",
                        help="Import ไฟล์ shopee-scrape-*.json ใหม่สุดจาก ~/Downloads อัตโนมัติ")
    parser.add_argument("--latest", action="store_true", help="แสดง scrape ล่าสุด")
    parser.add_argument("--batches", action="store_true", help="แสดง list ทุก batch")
    parser.add_argument("--stats", action="store_true", help="แสดง top posts performance")
    parser.add_argument("--steps", action="store_true", help="แสดง scrape steps")
    parser.add_argument("--check-session", action="store_true", help="เช็ค Affiliate session แบบ headless")
    parser.add_argument("--batch-name", default="", help="ชื่อ batch สำหรับ save")
    args = parser.parse_args()

    if args.import_latest:
        candidates = sorted(
            Path.home().glob("Downloads/shopee-scrape-*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if not candidates:
            print("ไม่พบไฟล์ shopee-scrape-*.json ใน ~/Downloads")
            sys.exit(1)
        latest = candidates[0]
        print(f"พบไฟล์: {latest}")
        import_json(str(latest), args.batch_name)
    elif args.import_file:
        import_json(args.import_file, args.batch_name)
    elif args.latest:
        show_latest()
    elif args.batches:
        show_batches()
    elif args.stats:
        show_stats()
    elif args.steps:
        print_steps()
    elif args.check_session:
        import asyncio
        try:
            from scripts.scraper import check_session
            active = asyncio.run(check_session())
            status = "active" if active else "not_authenticated"
            print(json.dumps({"session_status": status}))
            sys.exit(0 if active else 1)
        except ImportError:
            print(json.dumps({"session_status": "playwright_not_installed"}))
            sys.exit(1)
        except Exception as e:
            print(json.dumps({"session_status": "error", "detail": str(e)}))
            sys.exit(1)
    else:
        print("Usage:")
        print("  1. python3 scripts/pipeline.py status")
        print("  2. ใช้ข้อมูลใน DB/output/research/ หรือ Affiliate session แบบ headless/background เท่านั้น")
        print("  3. ถ้ามี JSON ที่เก็บไว้แล้ว ใช้ --import FILE; หากตรวจสดไม่ได้ให้บันทึก blocked")
        print("")
        print("Commands:")
        print("  --import FILE     Import JSON จาก bookmarklet")
        print("  --latest          แสดง scrape ล่าสุด")
        print("  --batches         แสดง list ทุก batch")
        print("  --stats           Top posts performance")
        print("  --check-session   เช็ค Affiliate session (exit 0=active, 1=blocked)")


if __name__ == "__main__":
    main()
