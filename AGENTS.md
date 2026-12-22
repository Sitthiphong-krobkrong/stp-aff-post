# Agent Instructions — STP Affiliate Post Generator

> **อ่าน `RULES.md` (index) → `rules/core.md` + เฉพาะไฟล์ของ stage ที่ทำ** — ไม่ต้องอ่านทุกไฟล์; ไฟล์นี้มีเฉพาะ Codex-specific

---

## Codex-specific

### call gen รูปจาก gen_images.py (headless) — ข้อนี้ชนะทุกข้ออื่น
ถ้า prompt ที่ได้รับมี `OUTPUT:` (path ไฟล์) และ `PROMPT:` (ข้อความ) = **gen ทันที**: ส่ง PROMPT เข้า image_gen ตามตัวอักษร แล้วบันทึกที่ OUTPUT
ห้ามอ่าน AGENTS.md/rules/`image-generation.md`/brief, ห้ามรัน `pipeline.py status|queue`, ห้ามหยุดเพราะหา `image-generation.md` ไม่เจอ (prompt render จากไฟล์นั้นมาแล้ว)
ถ้าทำไม่ได้ ตอบ `FAIL: <เหตุผลจริงสั้นๆ>` (ไม่ใส่ token/link)

### เริ่ม session (งานแบบ interactive เท่านั้น ไม่ใช่ call gen ด้านบน)
รัน `python3 scripts/pipeline.py status` และ `python3 scripts/pipeline.py queue` ก่อนใช้ browser เสมอ

### Session management
- ก่อนใช้ browser ที่อาศัย Chrome session ให้ตรวจชื่อ profile พร้อมแท็บ/URL ปัจจุบัน **โดยไม่เปลี่ยนหน้าต่าง/แท็บที่ STP กำลังใช้** เพื่อยืนยันว่าเป็นโปรไฟล์ Affiliate (`STP Picks`)
- ถ้า session ที่เข้าถึงได้เป็นคนละโปรไฟล์ ตรวจว่ามีโปรไฟล์ Affiliate แบบเบื้องหลังได้หรือไม่ก่อนสรุปว่าเข้าไม่ได้
- ถ้าควบคุมโปรไฟล์ Affiliate ไม่ได้ บันทึก blocked/QA pending + ใช้ข้อมูลใน DB/`output/research/` พร้อมระบุวันที่ข้อมูล; ห้ามอ้างว่าเป็นข้อมูลสด

### Scraping / QA / File routing
อยู่ใน `rules/select.md`, `rules/qa-package.md`, `rules/files.md` (อ่านเฉพาะ stage ที่ทำ) — ไม่ซ้ำที่นี่

### Image gen
- **gen แบบ manual: อ่าน `image-generation.md` ก่อน gen (บังคับ)** (call ที่มี OUTPUT+PROMPT จาก gen_images.py ข้ามข้อนี้ ดูด้านบน) — render จาก brief.json แล้ว มี final prompt 4 shot
  ส่ง prompt ตามตัวอักษร ห้ามแต่งเพิ่ม; ถ้าไม่มีไฟล์ให้หยุดและแจ้ง STP; Codex ห้ามเขียน brief เองหรือใช้ default แทน
- Codex gen รูปอย่างเดียว: caption/brief/callout เป็นงานของ Claude (Codex ไม่มี Skill system: อ่าน SKILL.md ด้วย Read tool ถ้าต้องใช้)
- เตรียม batch หลายวันรวด: อ่าน `.claude/skills/batch-prep/SKILL.md` (flow + guardrails)
- รัน `python3 scripts/gen_images.py --handoff <file> --run` (headless) หรือส่ง prompt เอง พร้อมแนบ ref-512 → `generated/`

---

## Experiments

Active experiments อยู่ใน `experiments/` — อ่านก่อนเลือกสินค้าเพื่อดูว่ามี pilot ที่กำลังรันอยู่หรือไม่

| File | สถานะ | ช่วงวันที่ |
|------|-------|-----------|
| [first-sale-pilot.md](experiments/first-sale-pilot.md) | Planned | 11–12 ธ.ค. 2026 |

ถ้า pilot ยังรันอยู่ในช่วงวันที่ที่ระบุ ให้ใช้ mode และ filter ตามที่ระบุในไฟล์ทดลองแทน Normal Mode

## Engineering
- ทำตาม pattern ที่มีอยู่ใน repo
- Naming ตาม convention ของภาษานั้นๆ
- คำนึงถึง clean code, security
- Test ก่อน commit
