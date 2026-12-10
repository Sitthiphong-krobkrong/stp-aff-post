# Handoff: STP Affiliate Post Generator

## ค้างดำเนินการ — เพิ่ม Link QA Agent (รับโจทย์ 2026-12-05)

- STP ขอเพิ่ม Agent ตรวจลิงก์หลังพบปัญหาลิงก์วันนี้ แล้วสั่งให้ลง handoff ไว้ก่อน. **ยังไม่ได้สร้าง Agent, แก้ pipeline หรือเปลี่ยนเกณฑ์ ready** ในรอบนี้; อาการและ URL ของเหตุการณ์วันนี้ยังไม่ได้ระบุในแชต จึงไม่สรุปสาเหตุเอง
- บทบาทที่ต้องออกแบบ: Link QA Agent รับ package และหลักฐาน offer/listing ที่ Agent คัดสินค้าเก็บไว้; ตรวจว่า `product.json`, `post.json` และบรรทัด `พิกัด:` ใน `caption.txt` ใช้ short link เดียวกัน, link ไม่ว่าง, item ID และ shop ID ปลายทางตรงกับ offer/listing, และ Sub ID ที่ redirect แสดงตรงกับค่าที่บันทึก. แยกผล `pass`, `fail`, `blocked` พร้อมเวลา, URL ปลายทาง, item/Sub ID ที่พบ และหลักฐานจริง
- จุดส่งต่อ: ให้ Link QA เป็น gate อิสระหลังสร้าง Affiliate link/Sub ID และก่อนย้าย package ไป `ready-to-post`; เมื่อมีการแก้ link หรือ caption ต้องตรวจซ้ำ. `fail` หรือ `blocked` ต้องคง package ใน QA pending และบอกสิ่งที่ขาด; ห้ามให้คะแนนสินค้าหรือสถานะ package กลบผลตรวจลิงก์
- ของที่มีอยู่: `scripts/verify_link.py` ตรวจ redirect/item ID ผ่าน CLI และ `scripts/pipeline.py prepare` เรียกใช้อยู่แล้ว; `AGENTS.md`/`CLAUDE.md` กำหนดให้เปิด short link ตรวจปลายทางแบบ background ก่อน ready. สิ่งที่ยังขาดคือผู้รับผิดชอบ Link QA ชัดเจนและการตรวจความตรงกันของ link ในทุกไฟล์กับ Sub ID/offer เป็น gate เดียว
- ขอบเขตหลักฐาน: redirect สาธารณะไม่ยืนยันค่าคอม, ราคา variant หรือยอดขายใน Shopee Affiliate; ต้องตรวจ offer แบบ authenticated แยกต่างหาก. ใช้เฉพาะ browser headless/background ที่ไม่เปิดหรือสลับหน้าจอ STP; ถ้าเข้าถึง session ไม่ได้ให้บันทึก `blocked`
- รอบถัดไป: ยืนยันรายละเอียดเหตุการณ์วันนี้จากหลักฐานที่มี, กำหนดสัญญา input/output และสถานะของ Link QA Agent, แล้วจึงลงมือแก้ workflow/code และทดสอบทั้งกรณี link ตรง, item/Sub ID ผิด, link ต่างกันข้ามไฟล์, redirect ล้มเหลว และ browser ถูก block

## อัปเดต 2026-12-05 — Seagull และ hashtag

- STP กำหนดให้ทุก caption มี hashtag **3 แท็กพอดี**; Agent คิดจากข้อมูลสินค้าจริง ใส่เหมือนกันใน `caption.txt` และ `post.json` ก่อนบรรทัด `พิกัด: <link>`. อัปเดต `AGENTS.md`, `CLAUDE.md` และ `MEMORY.md` แล้ว
- Seagull item `43007094211`: ภาพแก้ 4 ใบอยู่ที่ `output/published/2026-12-05-seagull-chopper/corrected-2026-12-05/annotated/` บนเครื่องนี้. ภาพ Hero เห็นปุ่มบนฝาตามรูปสินค้าจริง; ภาพ 4 เห็นกระเทียมกับพริกที่สับแล้ว; ทั้งชุดใช้หน้าต่างกรอบดำ กระเบื้องขาว เคาน์เตอร์ลายจุด และเขียงฝั่งขวา. ดูภาพรวมใน `corrected-2026-12-05/combined-preview.png` และรายละเอียดใน `output/.handoff/handoff-2026-12-05-seagull-images-and-hashtags.md`
- STP ส่งภาพหน้าจอ Facebook ที่เห็น caption ใช้ `#เครื่องใช้ในครัว #ของใช้ในบ้าน #แม่บ้านรีวิว` ก่อนพิกัด. ปรับ `caption.txt` และ `post.json` ใน local package ให้ตรงแล้ว. ภาพหน้าจอเห็นภาพชุดแก้บางส่วน แต่ไม่ยืนยันภาพครบ 4 ใบ, Facebook post ID, เวลาเผยแพร่จริง หรือวิธีที่โพสต์ถูกอัปเดต; อย่าเติมค่าที่ไม่ทราบ
- `output/` ถูก Git ignore; รูป, caption package และ handoff รายละเอียดอยู่เฉพาะเครื่องนี้ ไม่ได้รวมใน commit/push ของ repository. `stp_picks.db` ที่ยังไม่ tracked ไม่เกี่ยวกับงานนี้และไม่ควร commit

## งานค้าง

### ~~rename research subfolders~~ ✓ เสร็จแล้ว (2026-12-04)
folders renamed + path แก้ครบใน pipeline.py, scrape.py, image.py, run_scrape.py, CLAUDE.md, AGENTS.md

### ~~text overlay บนรูปโพสต์~~ ✓ เสร็จแล้ว (2026-12-04)
- font: Sriracha-Regular (assets/fonts/) → ตรงสไตล์ แนวทาง.png (เปลี่ยนจาก Mali-Italic 2026-12-04)
- --package mode อ่าน callouts จาก post.json["image_callouts"] อัตโนมัติ
- pointer line: white arrowhead triangle + soft shadow, ออกจากขอบ pill ชี้ไปที่ feature
- rule เพิ่มครบใน AGENTS.md, CLAUDE.md, MEMORY.md

---

## ~~QA Pending — 5 ธ.ค.~~ ✓ พร้อมโพสต์แล้ว (2026-12-04)

| รอบ | สินค้า | สถานะ |
|-----|--------|-------|
| 07:00 | ZAMOTO LED Mirror | ready-to-post ✓ |
| 12:00 | Seagull Food Chopper | ready-to-post ✓ |
| 18:00 | TYESO Thermal Cup | ready-to-post ✓ |

ทุก package มี annotated/ (Sriracha font, pill callout + pointer) พร้อมให้ STP ตั้งเวลาใน Facebook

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
