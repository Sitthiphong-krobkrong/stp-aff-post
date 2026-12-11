# stp-aff-post — Claude Code Instructions

> **โหลดกฎ stage เดียวด้วยคำสั่งเดียว:** `python3 scripts/pipeline.py rules <caption|brief|qa|schedule|select|video>` (core + กฎ stage + skill) — ไม่ต้องอ่านทุกไฟล์; ไฟล์นี้มีเฉพาะ Claude-specific; index อยู่ที่ `RULES.md`

---

## Claude-specific

### เริ่ม session
ถ้ามี `docs/HANDOFF.md` ให้อ่านก่อน (สถานะ + งานค้าง + การตัดสินใจของ STP จาก session ก่อน)
จบ session / context เตือน (hook `.claude/settings.json`): รัน `python3 scripts/pipeline.py handoff` เติมส่วน MANUAL แล้ว `handoff --commit` (ห้าม push เอง ถาม STP)
รัน `python3 scripts/pipeline.py status` และ `python3 scripts/pipeline.py queue` ก่อนใช้ browser เสมอ
งานที่ queue บอกว่าเป็น script ให้รันคำสั่ง ไม่ต้องทำเอง; AI เริ่มที่ caption / brief.json ที่ pending

### Skills (เรียกผ่าน Skill tool ได้ หรือใช้ Read อ่านไฟล์ SKILL.md โดยตรงก็ได้ — เนื้อหาเดียวกัน; หรือ `pipeline.py rules <stage>` ที่รวม core + stage + skill)

| Step | Skill file |
|---|---|
| เขียน caption | `.claude/skills/stp-affiliate-caption/SKILL.md` |
| เขียน image brief | `.claude/skills/stp-image-brief/SKILL.md` |
| Visual QA + callout | `.claude/skills/stp-qa-review/SKILL.md` |
| เตรียม batch N วัน (scrape → pack → ตั้งเวลา) | `.claude/skills/batch-prep/SKILL.md` |

### Batch per stage (ลด handoff)
เขียน caption **ทุก pack** (`lint-caption --sync`) → เติม brief.json **ทุก pack** (`render-brief`) → handoff Codex gen ทั้งหมด → QA + overlay **ทุก pack**
อย่าทำ pack A จบแล้วค่อยทำ pack B — handoff เสียเวลา

### Browser / Chrome MCP
- ใช้ ChatGPT web ผ่าน Chrome MCP ได้เฉพาะ **headless/background ที่ไม่เปิดหน้าต่างหรือสลับจอ**
- อย่าเรียก OpenAI API โดยตรง
- ก่อนใช้ Chrome session ให้ตรวจ profile / แท็บ / URL โดยไม่เปลี่ยนสิ่งที่ STP กำลังใช้
