# Phase D — ขยาย pool ให้มี rating/sales/price ครบ (draft)

## ข้อค้นพบจากโค้ดเดิม
- scrape ปัจจุบัน **ไม่ได้ใช้ Chrome MCP แล้ว**: `scripts/js/offer_scrape.js` เรียก
  `GET /api/v3/offer/product/list` (JSON endpoint ที่หน้า Console เรียกเอง) ใน session ของ STP
  ผ่าน DevTools paste. GraphQL ใช้เฉพาะสร้าง link (`batchGetProductOfferLink`)
- parser ดึง `historical_sold`, `item_rating.rating_star`, ราคา, commission อยู่แล้ว
  -> ปัญหา pool บางน่าจะไม่ใช่ "ไม่มี endpoint" แต่เป็น
  1. ดึงแค่ **หน้าแรก (offset 0, 50 ชิ้น)** ต่อ keyword/sort  <- แก้แล้วใน branch นี้ (`--pages`)
  2. ตัวเก่าใน DB ไม่มี rating (ต้อง backfill; มีอยู่แล้ว `--backfill-limit`)
  3. ไม่รู้ว่า list API คืน rating จริงไหม (probe: `scripts/js/offer_probe.js`) ยังไม่มีผลยืนยันใน repo

## ที่ทำใน branch นี้ (ความเสี่ยงต่ำ)
- `offer_snippet.py --pages N` (default 1, เพดาน 6): เดิน offset += 50, หยุดเองเมื่อ error/หน้าไม่เต็ม/ไม่มีของใหม่, หน่วง 1.5 วิ/หน้า
- `scripts/pool_coverage.py <offer-scrape.json>`: บอกว่า field ไหนขาดกี่ชิ้น และ reject เพราะอะไร (rating_unknown / sales_below / price ...) ไม่ยิง network
- test: `tests/test_pool_coverage.py`

## ขั้นตอนทดลองบน Mac (STP ทำ ~5 นาที)
```
python3 scripts/offer_snippet.py --scrape --sort-types 1 2 --pages 3   # snippet ลง output/.handoff + พิมพ์ pbcopy
# paste ใน Console ที่ affiliate.shopee.co.th (login อยู่) -> ได้ offer-scrape-<date>.json
python3 scripts/pool_coverage.py ~/Downloads/offer-scrape-<date>.json
```
ดูผล: ถ้า `missing rating` ยังสูงมาก = list API ไม่ส่ง rating -> ไป Plan B

## Plan B — rating ไม่มีใน list API
| ทาง | ข้อดี | ข้อเสีย |
|---|---|---|
| B1 backfill ด้วยชื่อ (มีแล้ว) | ไม่ต้องเขียนเพิ่ม | ช้า, match ไม่ครบ |
| B2 product detail endpoint ของ offer (ต้อง probe ดู `apis` ใน offer-probe.json) | rating+sold ตรง | ต้องดู network จริงก่อน |
| B3 `shopee.co.th/api/v4/item/get` | ข้อมูลครบ | มี anti-bot header, เสี่ยงโดนบล็อก, ไม่แนะนำ |
| B4 Shopee Open API | เสถียรสุด | STP ยังไม่ผ่านเกณฑ์ (>1,000 orders/เดือน) |
แนะนำ: probe B2 ก่อน (รัน `offer_probe.js` แล้วส่ง json มา), ไม่ทำ B3

## ขอบเขต/ความเสี่ยง
- รันบน Mac ใน session จริงของ STP เท่านั้น, ไม่มี cookie ในไฟล์, ไม่ยิงจาก cloud
- rate limit: 0.8-1.5 วิ/request, เพดาน 6 หน้า x keyword x sort; รัน ~2 ครั้ง/สัปดาห์พร้อม batch
- ใช้ endpoint ที่หน้า Console เรียกเองเท่านั้น (ไม่ยิง Shopee storefront API) — ยังควรเช็ค ToS affiliate program อีกรอบก่อนทำถี่ขึ้น
- เปลี่ยน schema ของ endpoint ได้ทุกเมื่อ: parser ใช้ `find()` แบบ recursive + `debug.sample` เก็บ raw ไว้ดู

## งานถัดไป (ถ้า STP โอเค)
1. รันทดลองข้างบน แล้วดู coverage
2. ถ้า rating หาย -> probe หา detail endpoint (B2) แล้วเพิ่ม enrich step
3. ตั้ง `--pages 3` เป็น default ของ batch weekly snippet
