# STP Picks Image QA Skill v0.1.1

Skill สำหรับตรวจภาพ AI ก่อนโพสต์ Affiliate หรือส่งเข้า Google Flow โดยเน้น Physical Plausibility และ Product Fidelity ไม่ใช่แค่ความสวยงาม

## ติดตั้ง
แตก ZIP แล้วนำโฟลเดอร์ `stp-image-qa` ทั้งโฟลเดอร์ไปไว้ใต้ `.agents/skills/` ของ repository ที่ต้องการใช้ (สร้างโฟลเดอร์แม่หากยังไม่มี) ตรวจสอบว่า `SKILL.md` อยู่ที่ `.agents/skills/stp-image-qa/SKILL.md` จากนั้นเปิด session Codex ใหม่หากจำเป็น แล้วทดลองเรียก Skill ดังนี้:

```
Use $stp-image-qa to independently review the generated product images.
Inspect every image and compare the set. Return a Thai QA report with
visual evidence, severity, confidence and targeted corrective prompts.
QA only. Do not regenerate, edit files or publish content.
```

## ทดสอบ
ให้ Agent ตรวจภาพจริงใน `cases/xtep-images/` ก่อนอ่าน expected behavior ใน `cases/case-001-xtep.md` เพื่อหลีกเลี่ยงการชี้นำ แล้วเปรียบเทียบกับภาพอ้างอิงและภาพ annotated ของ package เมื่อมีสิทธิ์อ่าน ใช้ `references/scoring-rubric.md` คำนวณคะแนนและ coverage อย่างเปิดเผย ส่วน `cases/case-002-furniture.md` เป็น cross-category smoke test ไม่ใช่ full QA

## ข้อจำกัด
- v0.1.1 ผ่านการตรวจภาพด้วยคนและตรวจสูตรย้อนหลัง แต่ยังไม่ได้ทดสอบ skill discovery ใน Codex ใหม่หรือ calibrate คะแนนกับผู้ตรวจหลายคน
- XTEP fixture ใน skill ไม่มี original reference; production package มีเพียง top-view reference จึงยังยืนยันด้านข้าง/ส้นไม่ได้
- ไม่มี automatic image regeneration, publishing หรือการแก้ไข repository
- ภาพตัวอย่างสำหรับ internal QA; สิทธิ์ใช้เชิงพาณิชย์ยังไม่ได้ตรวจสอบ
- กฎและคะแนนเป็น rubric สำหรับการตัดสินเชิงเหตุผล ไม่ใช่ตัววัดที่ผ่านการสอบเทียบ
