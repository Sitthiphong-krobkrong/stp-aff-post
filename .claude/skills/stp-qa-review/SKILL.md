---
name: stp-qa-review
description: Visual QA review and overlay callout writing for a completed image set. Use after Codex finishes image_gen and combined-preview.png is ready.
---

# STP QA Review Skill

## เป้าหมาย
ตรวจ 4 UGC shots ว่าผ่าน quality bar แล้วเขียน `image_callouts` ใน `post.json` สำหรับ overlay — ทำ QA + callout ทุก pack ในรอบเดียวก่อน handoff script

## Input ที่ต้องมีก่อนเริ่ม
- `combined-preview.png` — 2×2 grid ไม่มีข้อความ (อ่านก่อน 1 call)
- `image-generation.md` — brief ที่ Claude เขียนไว้ (ใช้เปรียบเทียบ)
- `product.json` — product_type, image_gen_risk
- `post.json` — ต้องเขียน image_callouts ลงที่นี่หลัง QA ผ่าน

## Workflow
1. รัน structural QA ก่อนเสมอ: `python scripts/pipeline.py qa --source <dir> --check-only`
   - ถ้า `ok=false` → แก้ตาม `failed_checks` ก่อน ไม่ทำ visual QA
2. เปิด `combined-preview.png` (1 call) — ประเมินทั้ง 4 shots พร้อมกัน
3. ถ้าพบ issue ใน combined-preview → เปิดรูปรายตัว เฉพาะ shot ที่มีปัญหา
4. ให้ verdict: PASS / REGEN (พร้อมระบุ shot และเหตุผล)
5. ถ้า PASS → เขียน `image_callouts` ใน `post.json`

## Visual QA checklist (ต่อ shot)

| จุดตรวจ | 01-hero | 02-close-up | 03-wide-angle | 04-context |
|---|---|---|---|---|
| สินค้าตรงกับ ref | ✓ | ✓ | ✓ | ✓ |
| Camera distance ถูก role | medium | ใกล้กว่า hero | ไกลกว่า hero | hand/arm action |
| ไม่ใช่ studio/CGI/showroom | ✓ | ✓ | ✓ | ✓ |
| แสงทิศทางเดียว (แสงไม่สมมาตร; การจัดวางสินค้าต้องสมดุลตามแถวล่าง) | ✓ | ✓ | ✓ | ✓ |
| สินค้าไม่ลอย (soft shadow) | ✓ | ✓ | ✓ | — |
| จัดวางสมดุล: สินค้า/ของซ้ำเรียงเป็นระเบียบ ระยะเท่ากัน ไม่เอียงไม่เบี้ยว ไม่มี stand/ที่ว่างเดี่ยวหลุดชุด | ✓ | ✓ | ✓ | ✓ |
| ไม่มีโลโก้/แบรนด์จริง/ตัวอักษรบนสินค้าหรือของประกอบฉาก | ✓ | ✓ | ✓ | ✓ |
| callout ไม่ชิดขอบ ไม่ทับสินค้า วางสมดุลกับองค์ประกอบรูป | ✓ | ✓ | ✓ | ✓ |
| สายไฟ (ถ้าสินค้าไฟฟ้า) | ✓ | ✓ | ✓ | ✓ |

**04-context ตรวจละเอียดกว่า shot อื่น** (STP 2026-12-11: XF36 + HOMEBERG ผ่าน QA ทั้งที่ดูไม่เนียน) — เปิดรูปเต็ม ไม่ตัดสินจาก combined-preview
- scale: สินค้าเทียบมือต้องเท่าของจริง (ดู ref / ขนาดในชื่อสินค้า) ไม่ใหญ่หรือเล็กเกิน
- มือ: นิ้วครบ ข้อต่อถูก จับแบบคนใช้จริง ไม่เกร็ง ไม่จัดท่าแบบโฆษณา
- การใช้งาน: ทิศ มุม จุดสัมผัสถูกตามวิธีใช้จริง (เช่น รูดมีดแนวเดียวกับร่อง, หูฟังหนีบขอบใบหูไม่ยัดรูหู)
- แสง: ทิศและอุณหภูมิสีเดียวกับ 01-hero; ฉากเป็นบ้านไทยมีของใช้จริง ไม่ใช่ showroom
- สงสัยข้อใดข้อหนึ่ง = REGEN (ไม่ใช่ PASS แบบมีหมายเหตุ)

**REGEN ถ้า:**
- สินค้า shape/color/logo ไม่ตรง ref
- 02 ไม่ใกล้กว่า hero อย่างชัดเจน
- 03 ไม่ไกลกว่า hero อย่างชัดเจน
- 04 โชว์ใบหน้าหรือคนเต็มตัว (ยกเว้น product สวมใส่)
- 04 เป็น static ไม่มี action
- CGI / 3D render / even lighting ชัดเจน

**REGEN procedure:** ย้ายไฟล์เดิมเข้า `generated/archive/` ใส่ suffix `_v1`, `_v2` ก่อน overwrite

## Callout writing rules

เขียนหลัง PASS เท่านั้น — 1 callout ต่อรูป:

| กฎ | รายละเอียด |
|---|---|
| ความยาว | **2–6 กลุ่มคำ** คั่นด้วย space (ห้ามตัด compound word ให้ครบ min) |
| ภาษา | ภาษาไทย casual ตรงกับสิ่งที่เห็นในรูป |
| ตำแหน่ง | `x`, `y` ∈ [0, 1] — วางให้ไม่บัง feature หลักของสินค้า |
| format | `{"text": "คำ1 คำ2 คำ3", "x": 0.5, "y": 0.15}` |

**แนวทางต่อ shot:**
- `01-hero` — บอก value proposition สั้น เช่น `ชาร์จได้ 2 ทาง` `พร้อมที่จับ`
- `02-close-up` — บอก material/detail เช่น `สแตนเลสผนังคู่` `ฝาล็อกแน่น`
- `03-wide-angle` — บอก scale/fit เช่น `วางได้ทุกที่` `600ml`
- `04-context` — บอก action/benefit เช่น `พกไปทำงาน` `จับถนัดมือ`

## Output ที่ต้องเขียนลง post.json

```json
"image_callouts": {
  "01-hero.png": [{"text": "...", "x": 0.5, "y": 0.15}],
  "02-close-up.png": [{"text": "...", "x": 0.5, "y": 0.15}],
  "03-wide-angle.png": [{"text": "...", "x": 0.5, "y": 0.15}],
  "04-context.png": [{"text": "...", "x": 0.5, "y": 0.80}]
}
```

หลังเขียน callouts แล้วรัน: `python scripts/overlay.py --package <dir>`
แล้วอัปเดต `image_paths` ให้ชี้ไปที่ `annotated/`

## Batch processing
QA และเขียน callout ทุก pack ในรอบเดียว — อย่า handoff script ทีละ pack
ถ้า pack ใด REGEN ให้บันทึกไว้ก่อน ทำ PASS pack ที่เหลือต่อ แล้ว regen พร้อมกันทีหลัง


**QA ตีตกเองก่อนถึง STP (STP 2026-12-12: "ไม่ควรผ่านมาถึงผม")**: ข้อ จัดวางสมดุล / โลโก้ / callout ข้อใดไม่ผ่าน = FAIL ให้แก้ brief แล้ว gen ใหม่เอง (เก็บชุดเก่า generated_vN) ห้ามส่ง review sheet จนกว่าจะผ่านทั้ง 4 รูป
