---
name: stp-image-brief
description: Write image-generation.md brief for a product package. Use when given product.json and ref-512.webp before handing off to Codex for image_gen.
---

# STP Image Brief Skill

## เป้าหมาย
เขียน `image-generation.md` ให้ครบก่อนส่ง Codex — เป็น input spec 4 shots ที่ Codex รัน image_gen ได้ทันทีโดยไม่ต้องตีความเพิ่ม

## Input ที่ต้องมีก่อนเริ่ม
- `product.json` + `brief.json` (โครงว่าง) — `pipeline.py prepare` สร้างให้แล้ว
- `original/ref-512.webp` — เปิดดูก่อนเขียนเสมอ; ใช้ประเมิน shape / color / material
- ถ้ายังไม่มี ref-512.webp ให้หยุดและแจ้ง STP

## Workflow
1. เปิด ref-512.webp ดูรูปร่าง สี วัสดุ และ feature ที่เห็นชัด
2. เติม **`brief.json` เท่านั้น** (ภาษาอังกฤษ สั้น เฉพาะสิ่งที่ต่างกันต่อสินค้า):

   | Field | ใส่อะไร |
   |---|---|
   | `product` | product truth: รูปร่าง สี วัสดุ แบรนด์ที่เห็นจริงใน ref |
   | `room` | prepare เติมจาก product_type แล้ว (room library `config/room_plates.json`); แก้เฉพาะถ้า mapping ไม่เหมาะ |
   | `scene` | **ตำแหน่งสินค้าใน room เท่านั้น** (เลือกจาก zones ของห้อง) — ห้ามบรรยายห้อง/เฟอร์นิเจอร์/แสงใหม่ (lock แล้ว) |
   | `grounding` | สินค้าวางบนอะไร เช่น `a wooden kitchen counter` |
   | `is_electric` / `cord_exit` / `cord_route` | สินค้ามีสายปลั๊ก: true + สายออกจากไหน วิ่งไปตามอะไร |
   | `storage_after_state` | สินค้าเก็บของ: ของ 2–4 ชิ้นใน hero (ไม่โชว์ว่าง); อื่นๆ เว้นว่าง |
   | `shots.hero` | medium shot สินค้าเต็มตัวพร้อมใช้งาน |
   | `shots.close_up` | รายละเอียดชิ้นเดียว (วัสดุ/โลโก้/กลไก) มุมต่างจาก hero |
   | `shots.wide_angle` | ฉากรอบข้างที่ช่วยประเมิน scale สินค้ายังเด่น |
   | `shots.context` | hand/forearm ทำ action จริงตาม use case (สวมใส่ได้ถึงไหล่/ลำตัว) ไม่ใช่แค่ holding |

3. รัน `python3 scripts/pipeline.py render-brief --package <dir>` → ได้ `image-generation.md`
   ถ้า `ok=false` แก้ตาม errors แล้ว render ใหม่

**ไม่ต้องเขียนเอง** (อยู่ใน `scripts/brief.py`): camera block, negative block, shot keyword
(`camera SUBSTANTIALLY closer than 01-hero` / `camera NOTICEABLY farther back than 01-hero`), power cord line,
after-state line, provenance log — ห้ามบังคับขนาดเป็น %

## Batch processing
เติม brief.json ทุก pack ในรอบเดียวแล้ว render ก่อน handoff ให้ Codex — อย่าส่ง Codex ทีละ pack
