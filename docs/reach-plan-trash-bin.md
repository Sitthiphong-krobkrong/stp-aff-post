# Reach plan — ถังขยะมีล้อ (winner Dec 3–9)

> สถานะ: **DRAFT** — ยังไม่โพสต์อะไรทั้งนั้น STP เป็นคนตัดสินใจและโพสต์เอง

## ทำไมเลือกตัวนี้

| สินค้า | item_id | organic FB clicks (Dec 3–9, ตัด self-click) | กระจายกี่วัน |
|---|---|---|---|
| ถังขยะแยกประเภทมีล้อ 120L | 41728392854 | ~19 | 6 วัน |
| Seagull chopper | — | ~6 | — |
| Civago cup | — | ~5 | — |
| ตัวอื่น ~37 โพสต์ | — | 0–4 | — |

ข้อมูลจาก `product.json` (Dec 2 — **ต้องเช็คราคา/variant ใหม่ก่อนใช้**): ราคา offer ฿527, ค่าคอม social 11% (~฿58/order), ยอดขาย 1พัน+

ข้อสังเกต: โพสต์นี้วาง `พิกัด : <link>` **บรรทัดแรก** และ caption สั้น 3 บรรทัด
ส่วนโพสต์อื่นวางลิงก์ท้ายสุด (ตาม RULES) ซึ่ง Facebook ตัดเป็น "ดูเพิ่มเติม" → คนไม่เห็นลิงก์
→ น่าทดสอบ: ลิงก์บรรทัดแรก vs ท้ายโพสต์ (ยังเป็นแค่สมมติฐาน 1 data point)

## Sub ID สำหรับแยกวัดผล (ต้องสร้าง affiliate link ใหม่ต่อ channel)

| Channel | Sub_id1 | Sub_id2 | Sub_id3 | Sub_id4 |
|---|---|---|---|---|
| Page repost | STPPicks | TrashBin | 41728392854 | FB20261213 |
| Group post | STPPicks | TrashBin | 41728392854 | FBG20261213 |
| Reels | STPPicks | TrashBin | 41728392854 | FBR20261213 |

## Draft 1 — Page repost (angle ใหม่: ปัญหาเทขยะ)

```
พิกัด : <link-page>

ใครเบื่อยกถังขยะหนักๆ ไปเทหน้าบ้านบ้าง
อันนี้มีล้อ เข็นไปได้เลย ฝาปิดสนิท กลิ่นไม่ออก
มีหลายสี แยกขยะได้ ตั้งหน้าบ้านก็ดูเรียบร้อย

#STPPicks #ShopeeAffiliate #ของใช้ในบ้าน #ถังขยะ
```

## Draft 2 — Group post (กลุ่มบ้าน/หมู่บ้าน/คอนโด — เช็คกฎกลุ่มก่อน ห้ามโพสต์กลุ่มที่ห้ามขายของ)

```
แชร์ของที่เห็นว่าน่าใช้ ถังขยะมีล้อแบบมีฝา
บ้านไหนต้องเข็นขยะไปวางหน้าบ้านทุกเช้า อันนี้ช่วยได้เยอะ
ใครสนใจดูได้ที่นี่ <link-group>
```

ข้อควรระวัง: โพสต์กลุ่มถี่/ซ้ำข้อความเดิมหลายกลุ่ม → โดน spam filter; เริ่ม 2–3 กลุ่ม/วัน, เปลี่ยนข้อความเล็กน้อย

## Draft 3 — Reels (ใช้ manual workflow ใน `videos/README.md`)

- Input: 4 ภาพ annotated ของ package นี้ (ถ้าไม่มี annotated ให้ gen ใหม่ตาม RULES ก่อน)
- Hook 1 วิ: "เข็นขยะไปเทแบบไม่ต้องยก"
- Caption Reels: ใช้ Draft 1 แต่ใส่ link ของ Reels

## ตัวเสริม (same category, ผ่าน first_sale gate ใหม่)

`shortlist --mode first_sale` (Dec 10) ได้ **26965491456 ถังขยะติดผนัง/ติดตู้ ฿175** — ใช้ทดสอบว่าราคาถูกลงช่วยให้เกิด order ไหม

## วัดผล

รอ 3 วันหลังโพสต์ → export Click report + **Conversion report** → `scripts/import_performance.py`
ดูแยกตาม Sub_id4 (FB / FBG / FBR) ว่า channel ไหนได้ click จริงและ order
