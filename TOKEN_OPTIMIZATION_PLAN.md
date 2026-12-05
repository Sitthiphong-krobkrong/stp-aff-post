# Token Optimization Plan

## Goal
ลด text token ต่อโพสต์ที่ผ่าน QA โดยไม่ลดคุณภาพภาพและเนื้อหา ลดงานซ้ำและการเรียก AI ที่ไม่จำเป็น โดยคง Hero + 3 parallel images และไม่แก้ main โดยตรง

## Checklist

### T01 — Baseline
Goal: วัดต้นทุนเดิมก่อนปรับ
Status: **Partially Completed** — T01-A Offline Baseline เสร็จ; T01-B Online Baseline ยัง Pending เพราะ Affiliate browser session (ดู `reports/T01_BASELINE_REPORT.md`)
- [ ] บันทึก input/output tokens, calls, retries, latency และจำนวนโพสต์ผ่าน QA
- [x] บันทึก input/cached input/output tokens และ model usage records ระดับ Codex session จาก log จริง
- [x] บันทึก image calls, retry ที่สังเกตได้, เวลาของ image phase และผล QA ของ historical package 1 สินค้า
- [ ] วัด text tokens, AI calls, retries, execution time และ QA pass rate ต่อสินค้าใน workflow ที่รันครบจริง
- [x] แยก image generation usage จาก text usage; ไม่ประมาณเป็นค่าจริงเมื่อไม่มี telemetry
Acceptance: มี baseline และวิธีวัดซ้ำได้

#### T01-A — Offline Baseline
- [x] เลือกสินค้าเดิม 1 รายการที่มี product JSON และ reference image จริง
- [x] จับ Codex token counter ก่อนและหลัง caption/prompt, Hero, 3 parallel images และ QA/test package
- [x] สร้าง caption, Hero และภาพอีก 3 ใบ; ตรวจภาพและประกอบ test package แยกจาก production
- [x] บันทึก input, cached input, output, model usage records, image calls, retry ที่สังเกตได้และเวลา โดยไม่สมมติ image token
- [x] สรุป hotspot พร้อมขอบเขตของข้อมูลที่วัดได้ในรายงาน

#### T01-B — Online Baseline
- [ ] ตรวจ Affiliate session แบบ background และ offer/commission/link สด
- [ ] วัด Product Discovery, Selection/Deduplication และ Offer Verification ต่อสินค้าใน live workflow
- [ ] เปรียบเทียบกับ offline baseline โดยคง QA และ Hero + 3 parallel images

### T02 — Product extraction
Goal: ลด browser context ที่ส่งให้ AI
- [ ] ตรวจ scraper และ session handling เดิม
- [ ] ให้ Python/Playwright ดึง structured data โดยไม่ใช้ AI ควบคุมทุกคลิก
- [ ] หยุดและแจ้งเมื่อ session หมดอายุ
Acceptance: ทดสอบ extraction และ login expiry ได้

### T03 — SQLite deduplication
Goal: ไม่สร้างงานซ้ำ
- [ ] ตรวจ schema และสถานะ posts เดิม
- [ ] ใช้ shop ID + product ID เป็น identity และตรวจประวัติก่อนสร้างภาพ
- [ ] ป้องกัน concurrent duplicate และไม่กลืน DB errors
Acceptance: สินค้าเดียวกันต่าง affiliate URL ไม่สร้างงานซ้ำ; DB error หยุดอย่างปลอดภัย

### T04 — Commission filter
Goal: ไม่ใช้ AI กับสินค้าที่ไม่ผ่านเกณฑ์
- [ ] บังคับ estimated commission > 20 THB ก่อน ranking และ AI calls
- [ ] ทดสอบ boundary และข้อมูลค่าคอมที่ไม่ครบ
Acceptance: 20 บาทหรือต่ำกว่าไม่ผ่าน; ข้อมูลไม่ครบไม่ถูกเลือกโดยอัตโนมัติ

### T05 — Affiliate link QA
Goal: ลดการสร้างภาพให้ลิงก์เสีย
- [ ] ตรวจ redirect และ product identity ก่อน generation
- [ ] แยก invalid link จาก transient error และ login challenge
Acceptance: ลิงก์เสียไม่เข้าสู่ image generation; transient error มี bounded retry

### T06 — Agent context
Goal: ลด prompt/context ซ้ำ
- [ ] ตรวจ AGENTS.md, CLAUDE.md, MEMORY.md และ prompt templates
- [ ] แยก task-specific context โดยรักษากฎสำคัญ
- [ ] สร้าง prompt ทั้ง 4 ภาพจาก product context เดียวเมื่อเหมาะสม
Acceptance: วัด token ก่อนหลังและตรวจคุณภาพ prompt

### T07 — Image generation and resume
Goal: ลด regeneration โดยคงคุณภาพ
- [ ] คง Hero ก่อน แล้ว Close-up, Wide Angle, Context แบบ parallel
- [ ] ตรวจ Hero เทียบ reference จริงก่อน fan-out
- [ ] เก็บสถานะรายภาพและ retry เฉพาะงานที่ล้มเหลว
Acceptance: resume ได้โดยไม่สร้างภาพที่ผ่าน QA ซ้ำ

### T08 — Testing and review
Goal: ยืนยันผลก่อน merge
- [ ] รัน regression tests และเปรียบเทียบ baseline ด้วย workload เทียบเคียงกัน
- [ ] รายงาน token/post, calls, latency, image retries และ QA pass rate
- [ ] เปิด PR ให้เจ้าของ review ก่อน merge
Acceptance: มีหลักฐานผลทดสอบและข้อจำกัด ไม่อ้างเปอร์เซ็นต์ประหยัดโดยไม่มีข้อมูล

## Execution rules
ทำทีละ task; ติ๊ก checklist เมื่อมีหลักฐานเท่านั้น; บันทึกผลและ blockers; ไม่เปลี่ยน architecture หรือย้าย VPS ในรอบนี้; ไม่ auto-publish ระหว่างทดสอบ
