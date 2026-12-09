# Workflow Optimization Plan
Updated: 2026-12-09

## ปัญหาหลัก
Session ใช้ token และเวลานาน เพราะ 3 ขั้นตอนนี้ทำด้วย browser แบบ manual ทีละขั้ว:
1. ค้นหาสินค้า — search หลาย keyword / หลาย tab
2. สร้าง affiliate link — click modal ทีละสินค้า
3. QA ภาพ — อ่าน 4 รูปต่อสินค้า

---

## Phase 1 — Batch Affiliate Link Generator (impact สูงสุด)

**ปัญหา:** ตอนนี้ใช้ modal UI ทีละสินค้า = ~4 min × 7 สินค้า = **~28 min**

**แนวทาง:**
1. เปิด modal เอา ลิงก์ ตามปกติ 1 ครั้ง
2. ใช้ `read_network_requests` จับ XHR endpoint ที่ Shopee ยิงตอน click เพิ่มการเชื่อมโยง
3. เขียน `scripts/batch_link.py` เรียก endpoint ตรงจาก Python พร้อม session cookie

**Expected script interface:**
```bash
python3 scripts/batch_link.py \
  --items "26770543853,7531311125,23315758815" \
  --date 20261213 \
  --cookie-file .shopee_session.json
# output: item_id → short_link (JSON)
```

**ผล:** 7 links ใน < 1 min แทน ~28 min

**Prerequisites:** ต้องมี session cookie จาก Chrome (export ผ่าน extension หรือ DevTools)

---

## Phase 2 — Single-Pass Product Scraper (impact รอง)

**ปัญหา:** ตอนนี้ค้นหลาย keyword / หลาย tab = ~15 min กว่าจะได้ shortlist

**แนวทาง:**
เขียน `scripts/scrape_offers.js` — JS function inject ผ่าน `javascript_tool` 1 call:
- คลิก tab ทีละ tab (ทั้งหมด / ค่าคอมพิเศษ / สินค้าขายดี / เครื่องใช้ในบ้าน / มือถือ)
- collect + filter ทุก card ในทุก tab
- return JSON array ที่ผ่าน mass market gate แล้ว

**Expected output:**
```json
[
  {"name": "...", "price": 299, "salesEst": 20000, "commRate": 32, "comm": 95.68, "img": "..."},
  ...
]
```

**ผล:** ได้ shortlist ทุก tab ใน 1 JS call (~3 min) แทน ~15 min

---

## Phase 3 — QA ใช้ combined-preview แทน 4 รูปแยก (ประหยัด token)

**ปัญหา:** อ่าน 4 รูป/สินค้า = 4 Read calls × image tokens × จำนวนสินค้า

**แนวทาง:**
- เปลี่ยน visual QA เป็นอ่านแค่ `combined-preview.png` (2×2 grid, 1 call)
- ถ้าเห็น issue ค่อยเปิดรายตัว
- ประหยัด ~75% ของ image read tokens ต่อ QA round

**ไม่ต้องแก้ code** — แค่เปลี่ยน workflow rule ใน CLAUDE.md / AGENTS.md

---

## Phase 4 — Batch Brief Template Generator (ประหยัดเวลาเขียน brief)

**ปัญหา:** เขียน image-generation.md ทีละ product จาก scratch

**แนวทาง:**
เขียน `scripts/gen_brief.py` รับ input:
- product_type (e.g. `cleaning_brush`)
- product_shape (Thai description)
- scene (Thai description)
→ auto-generate image-generation.md template พร้อม 4-shot brief standard

---

## ลำดับการทำ

| Phase | เวลาที่ใช้พัฒนา | เวลาที่ประหยัดได้ต่อ session |
|-------|---------------|--------------------------|
| 1 — batch_link.py | ~20 min | ~25 min |
| 2 — scrape_offers.js | ~15 min | ~12 min |
| 3 — QA workflow rule | ~5 min | ~5 min (token) |
| 4 — gen_brief.py | ~20 min | ~10 min |

**แนะนำ:** ทำ Phase 1 → Phase 3 → Phase 2 → Phase 4

---

## Notes
- Phase 1 ต้องการ session cookie จาก Chrome — ต้องตรวจก่อนว่า Shopee block หรือเปล่า
- ถ้า Phase 1 ทำไม่ได้ (cookie rotate ถี่) → ใช้ Phase 2 เป็น priority หลักแทน
- Phase 3 ทำได้ทันที ไม่ต้องรอ
