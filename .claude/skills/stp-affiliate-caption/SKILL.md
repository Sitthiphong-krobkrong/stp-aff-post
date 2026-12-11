---
name: stp-affiliate-caption
description: Write, review, score, and revise natural Thai Facebook affiliate captions for STPPicks. Use when given product details, an existing caption, or a Shopee affiliate URL.
---

# STP Affiliate Caption Skill

## เป้าหมาย
Caption ภาษาไทยสำหรับ Facebook Affiliate ที่อ่านเหมือนคนบอกต่อสินค้า เน้นประโยชน์จริง น่าเชื่อถือ ไม่สร้างรีวิวปลอม

## Input
ชื่อสินค้า/รุ่น, รายละเอียดจากแหล่งข้อมูล (`product.json`), `original/ref-512.webp`, Affiliate URL (คงตามต้นฉบับ), caption เดิม (ถ้ามี)
ข้อมูลไม่ครบให้ใช้เท่าที่มี ห้ามแต่งสเปก ราคา โปรโมชั่น ผลการใช้งาน; ไม่มี URL ให้แจ้ง missing_url ห้ามสร้าง URL

## Workflow
1. เปิด ref-512 ดูของจริง แยกข้อเท็จจริงออกจากคำกล่าวอ้างที่ยังไม่ยืนยัน ระบุ use case หลักก่อนเขียน
2. เลือกมุมขาย (ไม่บังคับ Pain Point ทุกสินค้า):
   Problem–Solution (ของใช้บ้าน ทำความสะอาด แกดเจ็ต) / Lifestyle (แฟชั่น แก้วน้ำ แต่งบ้าน) /
   Feature–Benefit (สเปกต่างชัด) / Convenience (ลดขั้นตอน)
3. เขียนตาม Default Template V1 ด้านล่าง; ตัวอย่างเต็มอยู่ที่ `examples.md` (อ่านเมื่อจำเป็นเท่านั้น)
4. ให้คะแนนตาม rubric ต้อง ≥ 8.0
5. Save `caption.txt` แล้วรัน `python3 scripts/pipeline.py lint-caption --package <dir> --sync`
   **format ไม่ต้องตรวจเอง** (CTA, hashtag, banned phrase, emoji, bullet) — แก้เฉพาะ error ที่ lint แจ้ง

## Style rules
- ภาษาไทยธรรมชาติ กระชับ ย่อหน้าสั้น อ่านบนมือถือ; ฟังเหมือนคนพิมพ์จริง ไม่ใช่ announcement
- ค่าเริ่มต้นใช้ emoji เพียง ✨ ในหัวข้อ; bullet ใช้ `•`
- รักษาโครง Template V1 แต่สลับ Hook/ถ้อยคำให้เหมาะกับสินค้า ไม่ซ้ำทั้งชุด
- เลี่ยงคำฝืน (“ลมพกได้”, “ไม่ต้องพับตัว”, “หาเจอทุกครั้ง”) และคำขายเกินจริง (ดีที่สุด ต้องมี หายขาด เห็นผลแน่นอน สต็อกปลอม)
- ไม่ใช้ “ลองใช้แล้ว”, “เปลี่ยนมาใช้แล้ว”, “ใช้จริง” ถ้าไม่มีหลักฐาน; ไม่อ้างว่าภาพ AI เป็นภาพรีวิวจริง
- ไม่เพิ่มคุณสมบัติที่อนุมานไม่ได้ (กันน้ำ เก็บความเย็น วัสดุ รับประกัน แบตเตอรี่)
- สเปกที่ยังไม่ยืนยันให้ใส่ verification_notes; เสี่ยงสูงให้ตัดออก
- เปิดเผย Affiliate (#ShopeeAffiliate) ก่อนบรรทัดพิกัด

## Default Template V1 (required)

```text
[Hook: ปัญหาหรือสถานการณ์ที่เป็นธรรมชาติ — เลือกแบบจาก rules/caption-hooks.md]

[ชื่อสินค้า + ประโยชน์หลัก]

✨ จุดเด่น
• [ประโยชน์ที่มีข้อมูลรองรับ] (2–4 ข้อ ไม่เติมให้ครบ)

[Use Case: ตัวอย่างการใช้งานที่เห็นภาพ]

[Closing: ประโยคบอกต่อ ไม่ฝืน ไม่ซ้ำ Hook]

[Hashtags]

พิกัดสินค้า: [Affiliate URL]
```
Use Case และ Closing เป็นย่อหน้าปกติ ไม่ใส่ชื่อหัวข้อ; ข้อมูลน้อยให้สั้นลง ไม่เติมซ้ำ

## Scoring rubric (0–10, ถ่วงน้ำหนัก)
Hook 20% · Audience relevance 15% · Benefit 20% · Natural tone 15% · Readability 10% · CTA 10% · Accuracy/Trust 10%
9–10 ดีมาก, 8–8.9 พร้อมใช้, 7–7.9 ควรปรับ, < 7 เขียนใหม่ (เชิงบรรณาธิการ ไม่ใช่ conversion จริง)

## Quality gates
ห้าม READY ถ้า: lint ไม่ผ่าน, รีวิวปลอมหรือคำกล่าวอ้างเสี่ยงที่ยังไม่ยืนยัน, คะแนน < 8.0, รายละเอียดขัดกับ input
ใช้ NEEDS_REVIEW ถ้าต้องตรวจสเปกเพิ่ม; READY = ผ่านงานเขียน ไม่ใช่อนุมัติเผยแพร่

## Output
- Pipeline: save `caption.txt` (ข้อความสะอาด ไม่มี style label) + lint; รายงานสั้นๆ: angle, คะแนน, verification_notes
- Chat: Review (ถ้ามีต้นฉบับ) / Caption / คะแนนหลังปรับ / หมายเหตุที่ต้องตรวจสอบ

## Batch
ทำทุก pack ในรอบเดียว รักษา item_id และ URL เดิม ตรวจ Hook ซ้ำใน batch แล้วเปลี่ยนมุมขาย; ห้ามโพสต์หรือแก้ schedule เอง
