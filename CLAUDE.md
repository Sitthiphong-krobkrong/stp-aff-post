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
| เขียน caption (3 ไฟล์) | `.claude/skills/stp-affiliate-caption/SKILL.md` |
| เขียน image brief | `.claude/skills/stp-image-brief/SKILL.md` |
| Visual QA + callout | `.claude/skills/stp-qa-review/SKILL.md` |
| เตรียม batch N วัน (scrape → pack → ตั้งเวลา) | `.claude/skills/batch-prep/SKILL.md` |

### Batch per stage (ลด handoff)
เติม brief.json **ทุก pack** (`render-brief`) → handoff Codex gen ทั้งหมด → QA + callout + overlay **ทุก pack** → caption 3 ไฟล์ **ทุก pack** (`lint-caption --sync`)
อย่าทำ pack A จบแล้วค่อยทำ pack B — handoff เสียเวลา

### Session + model (ลด token)
- 1 session ต่อ 1 batch/stage: ใช้ session ใหม่ ไม่ resume ของเก่า (cache read ของ session ยาวคือต้นทุนหลัก; POC run1 15.5M cache read)
- session เกิน 150k token (hook `scripts/context_alert.py` เตือนที่ 150k): ทำ step ปัจจุบันให้จบ -> `pipeline.py handoff` -> เปิด session ใหม่ ไม่ทำต่อใน session เดิม
- กฎส่งงาน (<= 15 บรรทัด), รายงาน (<= 10 บรรทัด) และ gate งบ token/เวลา (วางแผน ยังไม่เปิดใช้) อยู่ที่ `rules/core.md` หัวข้อ Handoff + report + budget
- งานประจำ (caption, brief, QA + callout) ใช้ Sonnet; Opus เฉพาะ design/debug ที่ต้องคิดหนัก
- background ตอน 19:35: `pipeline.py auto-prepare --gen` -> `scripts/auto_gen.py` เปิด `claude -p --model sonnet` ใหม่ 1 ครั้งต่อ stage (caption+brief, QA+callout)
  gen (parallel) + `scripts/pre_qa.py` เป็น script ไม่ใช้ token; จบด้วย ntfy review sheet ให้ STP approve จากมือถือ (ไม่ตั้งเวลาเอง)
- `scripts/weekly_links.py` (launchd อาทิตย์ 18:00) ส่ง ntfy คำสั่ง paste snippet ลิงก์ 7 วันข้างหน้า; วัด token: `scripts/usage_log.py`

### Browser / Chrome MCP
- ใช้ ChatGPT web ผ่าน Chrome MCP ได้เฉพาะ **headless/background ที่ไม่เปิดหน้าต่างหรือสลับจอ**
- อย่าเรียก OpenAI API โดยตรง
- ก่อนใช้ Chrome session ให้ตรวจ profile / แท็บ / URL โดยไม่เปลี่ยนสิ่งที่ STP กำลังใช้
