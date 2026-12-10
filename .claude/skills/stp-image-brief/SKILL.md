---
name: stp-image-brief
description: Write image-generation.md brief for a product package. Use when given product.json and ref-512.webp before handing off to Codex for image_gen.
---

# STP Image Brief Skill

## เป้าหมาย
เขียน `image-generation.md` ให้ครบก่อนส่ง Codex — เป็น input spec 4 shots ที่ Codex รัน image_gen ได้ทันทีโดยไม่ต้องตีความเพิ่ม

## Input ที่ต้องมีก่อนเริ่ม
- `product.json` — ชื่อสินค้า, product_type, image_gen_risk, listing_reference_img_path
- `original/ref-512.webp` — เปิดดูก่อนเขียนเสมอ; ใช้ประเมิน shape / color / material
- ถ้ายังไม่มี ref-512.webp ให้หยุดและแจ้ง STP

## Workflow
1. เปิด ref-512.webp ดูรูปร่าง สี วัสดุ และ feature ที่เห็นชัด
2. เขียน Product shape block — อธิบาย geometry, color, material ที่เห็นจากรูป
3. เลือกฉาก (Grounding + Scene) — ห้องในบ้านจริง 1 ฉากใช้ต่อเนื่องทั้ง 4 shots
4. เขียน 4 shot descriptions ตาม roles และ camera distance keyword ด้านล่าง
5. ตรวจ checklist ก่อน save

## Shot roles (บังคับทุก product)

| Shot | ไฟล์ | ตอบคำถาม | Camera keyword |
|---|---|---|---|
| 01 | `01-hero.png` | น่าซื้อไหม — ได้อะไร | `medium shot` |
| 02 | `02-close-up.png` | ทำมาดีไหม — วัสดุ/กลไก | **`camera SUBSTANTIALLY closer than 01-hero`** |
| 03 | `03-wide-angle.png` | ใหญ่แค่ไหน — เข้ากับ space ไหม | **`camera NOTICEABLY farther back than 01-hero`** |
| 04 | `04-context.png` | ใช้ยังไงในชีวิตจริง | `hand and forearm naturally [action]` |

## กฎต่อ shot

**01-hero**
- สินค้าที่มี storage area (ตู้, ชั้น, กระเป๋า): ต้องแสดง after state — มีของวางหลวมๆ 2–4 ชิ้น ไม่โชว์ว่าง
- สินค้าทั่วไป: สภาพพร้อมใช้งาน ไม่ใช่ empty showroom

**02-close-up**
- กล้องใกล้กว่า hero อย่างชัดเจน โฟกัสรายละเอียดชิ้นเดียว (วัสดุ/โลโก้/กลไก)
- ห้ามใช้มุมเดิมกับ hero

**03-wide-angle**
- กล้องไกลกว่า hero เห็นเฟอร์นิเจอร์/หน้าต่าง/พื้นเพื่อประเมิน scale
- สินค้ายังเด่นชัด ไม่จมหาย

**04-context**
- default: hand/arm only — ห้ามโชว์ใบหน้าหรือคนเต็มตัว
- สินค้าสวมใส่/พกพาบนร่างกาย: อนุญาตถึงไหล่/ลำตัว
- ต้องมี action จริง ต่างจาก hero มากที่สุด

**สินค้าไฟฟ้า (มีสายปลั๊ก)**
ทุก shot ต้องมี: `power cord visible exiting from [base/back], running naturally along [floor/counter] and off-frame toward an outlet`

## UGC prompt structure (Codex ใช้ใน image_gen)
Brief ต้องมีครบ 3 ส่วนสำหรับแต่ละ shot:
1. **Scene** — ฉากบ้านจริง สะอาด ของประกอบ 1–2 ชิ้น
2. **Camera** — `natural smartphone photo, clear product, believable scale and perspective, product resting firmly on surface with soft shadow underneath, one-directional natural light from window or single ambient source creating realistic uneven shadows`
3. **Negatives** — `NOT studio lighting, NOT advertising style, NOT artificial clutter, NOT dirt, NOT deliberate blur or camera shake, NOT invented product details, NOT fake logos or promotional text, NOT floating, NOT hovering above surface, NOT unrealistic scale, NOT showroom, NOT CGI, NOT 3D render, NOT perfectly even lighting, NOT symmetrical composition`

## Output format (image-generation.md)

```markdown
# Image Generation Brief — [Product Name]

**item_id:** [id]
**product_type:** [type]
**ref_image:** original/ref-512.webp
**created_at:** [YYYY-MM-DD]
**status:** brief_ready

## Product shape
[รูปร่าง สี วัสดุ feature ที่เห็นจากรูป]

## Grounding
[ของ / พื้นผิวที่สินค้าวางอยู่ — consistent ทั้งอัลบั้ม]

## Scene
[ห้อง โทนแสง ของประกอบหลัก — ใช้ต่อเนื่อง 4 shots]

## Shots

### 01-hero
[description — medium shot, after state ถ้ามี storage area]

### 02-close-up
camera SUBSTANTIALLY closer than 01-hero
[description — โฟกัสรายละเอียด]

### 03-wide-angle
camera NOTICEABLY farther back than 01-hero
[description — เห็นฉากรอบ scale]

### 04-context
[description — hand/arm action]

---
*Codex: อ่าน brief แล้วรัน image_gen ตาม AGENTS.md; ห้ามแก้ brief; บันทึก provenance ด้านล่างหลัง gen เสร็จ*

## Provenance log
| Shot | Provider | Generated at | File |
|---|---|---|---|
| 01-hero | | | generated/01-hero.png |
| 02-close-up | | | generated/02-close-up.png |
| 03-wide-angle | | | generated/03-wide-angle.png |
| 04-context | | | generated/04-context.png |
```

## Checklist ก่อน save

- [ ] เปิด ref-512.webp จริงก่อนเขียน
- [ ] 02 มีคำ `camera SUBSTANTIALLY closer than 01-hero`
- [ ] 03 มีคำ `camera NOTICEABLY farther back than 01-hero`
- [ ] 04 ระบุ action จริง ไม่ใช่แค่ "holding"
- [ ] ถ้าสินค้าไฟฟ้า: ทุก shot มี power cord
- [ ] status = `brief_ready`

## Batch processing
เขียน brief ทุก pack ในรอบเดียวก่อน handoff ให้ Codex — อย่าส่ง Codex ทีละ pack
