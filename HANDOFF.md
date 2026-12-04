# Handoff: STP Affiliate Post Generator

## งานค้าง

### rename research subfolders
เพิ่ม prefix ให้ subfolder ใน `output/research/` เพื่อแสดงลำดับ flow:
- `archive/`    → `00-archive/`
- `scrapes/`    → `01-scrapes/`
- `candidates/` → `02-candidates/`
- `qa-pending/` → `03-qa-pending/`
- `imports/`    → ลบทิ้ง (ว่างเปล่า ไม่มี script ใช้)

ไฟล์ที่ต้องแก้ path: `scripts/pipeline.py`, `scripts/scrape.py`, `scripts/image.py`, `scripts/run_scrape.py`, `CLAUDE.md`, `AGENTS.md`

### text overlay บนรูปโพสต์
ตัดสินใจแล้ว: gen 4 UGC clean → copy → `scripts/overlay.py` วาด callout → 4 รูปที่มี text สำหรับโพสต์ Facebook; callout text เขียนลง `post.json` โดย Agent ตอนเตรียม package

งานที่ยังต้องทำ:
- ตรวจ font ใน `overlay.py` ให้ตรงสไตล์ `output/แนวทาง.png` — ควรเป็น Mali-Italic หรือ Sriracha (`assets/fonts/`) ไม่ใช่ Kanit
- เพิ่ม rule overlay ใน AGENTS.md / CLAUDE.md / MEMORY.md (flow, callout fields ใน post.json, font)

---

## QA Pending — 5 ธ.ค.

| รอบ | สินค้า | ค้างอะไร |
|-----|--------|---------|
| 07:00 | ZAMOTO LED Mirror | affiliate link destination check + variant/commission verify |
| 12:00 | — | ยังไม่มี package |
| 18:00 | TYESO Thermal Cup | affiliate link destination check + variant/commission verify |

---

## Technical Reference

### วิธี Scrape
Shopee Affiliate ต้อง login ด้วย session จริง — ใช้ bookmarklet:
1. เปิด Chrome → login `affiliate.shopee.co.th`
2. F12 → Console → paste `scripts/bookmarklet.js` → Enter
3. JSON download อัตโนมัติ
4. `python scripts/run_scrape.py --import ~/Downloads/shopee-scrape-*.json`

### วิธี Get Affiliate Link
1. เข้า Shopee Affiliate dashboard → ลิงก์ที่กำหนดเอง
2. วาง URL สินค้า + Sub ID → Get Link
3. Copy short link → บันทึกใน `product.json` และ `post.json`
4. เปิด short link ในเบราว์เซอร์ตรวจ redirect ถึง item ID ที่ถูกต้อง

### DB Schema
```sql
batches   (id, name, source, product_count, scraped_at)
products  (id, batch_id FK, item_id, name, shop_name, affiliate_link,
           image_urls JSON, commission_rate, sales_count, category,
           price_range, scraped_at)
posts     (id, product_id FK, platform, caption, affiliate_link,
           image_paths JSON, status, posted_at, fb_post_id, created_at)
post_stats(id, post_id FK, clicks, orders, commission, reach, engagement, recorded_at)
```

### Key Python Imports
```python
from scripts.scrape import Product, Post, PostStats
from scripts.db.sqlite_repo import SQLiteProductRepository
from scripts.select import rank_products, score_product
from scripts.caption import generate_caption, generate_caption_draft
from scripts.image import build_gen_prompt, save_generated_image
from scripts.package import create_package
```
