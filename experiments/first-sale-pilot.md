---
status: Planned
pilot_dates: 2026-12-11 to 2026-12-12
review_date: 2026-12-13
---

# First Sale Pilot — Dec 11–12, 2026

## Objective

ทดสอบว่า First Sale Mode ที่เน้นสินค้าราคาถูก rating สูง ยอดขายพิสูจน์แล้ว ทำให้ได้ order affiliate จริงได้หรือไม่ และเทียบกับ Normal Mode ว่า conversion ต่างกันอย่างไร

## Hypothesis

สินค้า 49–199 ฿ ที่ rating ≥ 4.7 และยอดขาย ≥ 100 จะมีโอกาสที่คนคลิกแล้วซื้อต่อสูงกว่าสินค้าราคาสูงที่ค่าคอมสูงกว่า เพราะลด barrier ในการตัดสินใจ

## Scope

- **วันที่ทดสอบ:** 11–12 ธ.ค. 2026 (6 posts, 3 ต่อวัน)
- **โพสต์ที่ schedule ไว้ถึง 10 ธ.ค. ห้ามแตะ** — Normal Mode ทั้งหมด ไม่เปลี่ยน
- **คัดเลือก:** `python3 scripts/pipeline.py list --mode first_sale`

## Hard Filters (First Sale Mode)

| Criteria | ค่า |
|----------|-----|
| Price | 49–199 ฿ |
| Estimated commission | ≥ ฿5/order |
| Rating | ≥ 4.7 |
| Sales count | ≥ 100 |

## Ranking Weights

| Factor | Weight |
|--------|--------|
| Price affordability | 35% |
| Rating + review count | 30% |
| Sales volume | 20% |
| Commission | 15% |

## Daily Product Selection Log

### Dec 11, 2026

| Slot | Item ID | Product | Price | Rating | Sales | Est Comm | Status |
|------|---------|---------|-------|--------|-------|----------|--------|
| 07:00 | 58151301003 | SY โต๊ะกลาง 2 ชั้น | — | — | — | ฿35.82 | ready-to-post |
| 12:00 | 46904662362 | XTEP 2000KM รองเท้าวิ่ง | — | — | — | ฿205.20 | ready-to-post |
| 18:00 | 5413956909 | TIKE 883 กระเป๋าเดินทาง | — | — | — | ฿103.76 | ready-to-post |

> หมายเหตุ: Dec 11 packages เตรียมก่อน First Sale Mode implement — commission อาจไม่ตรง filter ทุกตัว ใช้เป็น baseline สำหรับเปรียบเทียบ

### Dec 12, 2026

| Slot | Item ID | Product | Price | Rating | Sales | Est Comm | Status |
|------|---------|---------|-------|--------|-------|----------|--------|
| 07:00 | — | *(ว่าง — รอ Codex gen ภาพ)* | — | — | — | — | pending |
| 12:00 | 43901219805 | Terrae รถเข็นเครื่องมือ 3 ชั้น | ฿559 | — | — | ฿27.95 | candidates |
| 18:00 | 5031423732 | SOFT99 Fusso เคลือบกระจก | ฿499 | — | — | ฿49.90 | candidates |

## KPI Tracking

บันทึกจาก Shopee Affiliate dashboard และ Facebook Insights หลังโพสต์

| Date | Slot | Product | Reach | Clicks | Orders | Commission (฿) | CTR | Conversion |
|------|------|---------|-------|--------|--------|----------------|-----|------------|
| 11 ธ.ค. | 07:00 | SY โต๊ะกลาง | — | — | — | — | — | — |
| 11 ธ.ค. | 12:00 | XTEP รองเท้าวิ่ง | — | — | — | — | — | — |
| 11 ธ.ค. | 18:00 | TIKE กระเป๋า | — | — | — | — | — | — |
| 12 ธ.ค. | 07:00 | — | — | — | — | — | — | — |
| 12 ธ.ค. | 12:00 | Terrae รถเข็น | — | — | — | — | — | — |
| 12 ธ.ค. | 18:00 | SOFT99 Glaco | — | — | — | — | — | — |

## Results

*(กรอกหลังวันที่ 12 ธ.ค.)*

## Initial Review — Dec 13, 2026

- [ ] รวม orders และ commission จาก Shopee Affiliate
- [ ] รวม reach และ clicks จาก Facebook Insights
- [ ] เปรียบเทียบกับ Normal Mode posts ก่อนหน้า (Dec 7–10)
- [ ] ตัดสินใจ: ใช้ First Sale Mode ต่อ / ปรับ filter / กลับ Normal Mode
