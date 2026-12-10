# stp-aff-post — Claude Code Instructions

> **อ่าน `MEMORY.md` ก่อนเสมอ** — shared memory ระหว่าง Claude และ Codex
> **อ่าน `RULES.md`** — shared rules ทั้งหมดอยู่ที่นั่น; ไฟล์นี้มีเฉพาะ Claude-specific

---

## Claude-specific

### เริ่ม session
รัน `python3 scripts/pipeline.py status` และดู `output/research/` ก่อนใช้ browser เสมอ

### Caption
- ใช้ **Read tool** อ่าน `.claude/skills/stp-affiliate-caption/SKILL.md` ทุกครั้งก่อนเขียน
  (Skill tool ไม่รองรับ custom project skills — ต้องอ่านไฟล์โดยตรง)

### Image brief
- **Claude เขียน `image-generation.md` input spec ก่อนส่งให้ Codex gen (บังคับ)**
  ต้องมีครบ: Product shape, Grounding, Scene, 4 shot descriptions รวม camera distance keyword
- ถ้าไม่มี brief ให้หยุดและแจ้ง STP — ห้าม Codex gen โดยไม่มี brief จาก Claude

### Browser / Chrome MCP
- ใช้ ChatGPT web ผ่าน Chrome MCP ได้เฉพาะ **headless/background ที่ไม่เปิดหน้าต่างหรือสลับจอ**
- อย่าเรียก OpenAI API โดยตรง
- ก่อนใช้ Chrome session ให้ตรวจ profile / แท็บ / URL โดยไม่เปลี่ยนสิ่งที่ STP กำลังใช้
