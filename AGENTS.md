# Agent Instructions — STP Affiliate Post Generator

> **อ่าน `RULES.md` (index) → `rules/core.md` + เฉพาะไฟล์ของ stage ที่ทำ** — ไม่ต้องอ่านทุกไฟล์; ไฟล์นี้มีเฉพาะ Codex-specific

---

## Codex-specific

### เริ่ม session
รัน `python3 scripts/pipeline.py status` และ `python3 scripts/pipeline.py queue` ก่อนใช้ browser เสมอ

### Session management
- ก่อนใช้ browser ที่อาศัย Chrome session ให้ตรวจชื่อ profile พร้อมแท็บ/URL ปัจจุบัน **โดยไม่เปลี่ยนหน้าต่าง/แท็บที่ STP กำลังใช้** เพื่อยืนยันว่าเป็นโปรไฟล์ Affiliate (`STP Picks`)
- ถ้า session ที่เข้าถึงได้เป็นคนละโปรไฟล์ ตรวจว่ามีโปรไฟล์ Affiliate แบบเบื้องหลังได้หรือไม่ก่อนสรุปว่าเข้าไม่ได้
- ถ้าควบคุมโปรไฟล์ Affiliate ไม่ได้ บันทึก blocked/QA pending + ใช้ข้อมูลใน DB/`output/research/` พร้อมระบุวันที่ข้อมูล; ห้ามอ้างว่าเป็นข้อมูลสด

### Scraping
- **Affiliate link:** คลิก "เอา ลิงก์" → modal → อ่าน URL จาก **`textarea`** (ไม่ใช่ input)
  regex `[A-Za-z0-9]+` — ห้ามใช้ `\S+` (จะติด "คัดลอกลิงก์"); follow redirect ด้วย Python เพื่อ item_id
- **รูปสินค้า:** walk UP จาก button **3 ระดับพอดี** แล้วหา `img[src*="susercontent"]` ตัวแรก
  ห้าม walk สูงกว่านั้น (จะได้รูปการ์ดอื่น); ตรวจรูปด้วย Read tool ก่อน save product.json

### Image gen
- **อ่าน `image-generation.md` ก่อน gen ทุกครั้ง (บังคับ)** — render จาก brief.json แล้ว มี final prompt 4 shot
  ส่ง prompt ตามตัวอักษร ห้ามแต่งเพิ่ม; ถ้าไม่มีไฟล์ให้หยุดและแจ้ง STP; Codex ห้ามเขียน brief เองหรือใช้ default แทน
- Caption: อ่าน `.claude/skills/stp-affiliate-caption/SKILL.md` โดยตรงด้วย Read tool
  (ไม่มี Skill system ใน Codex) แล้วรัน `pipeline.py lint-caption --package <dir> --sync`
- เตรียม batch หลายวันรวด: อ่าน `.claude/skills/batch-prep/SKILL.md` (flow + guardrails)
- รัน `python3 scripts/gen_images.py --handoff <file> --run` (headless) หรือส่ง prompt เอง พร้อมแนบ ref-512 → `generated/`

### QA
- `python scripts/pipeline.py qa --source <package-dir> --check-only` — rule-based ก่อน (0 AI tokens)
- ถ้า `ok=false` แก้ตาม `failed_checks` ก่อน; ค่อยทำ AI visual QA เมื่อ `ok=true`
- test assembly: ใช้ `--output output/research/image-tests/<test-name>` เท่านั้น

### File routing (edge cases)
- package รอ QA ภาพ/variant: `output/research/03-qa-pending/YYYY-MM-dd_HHmm-<product>/` — ห้ามส่ง STP ตั้งเวลา
- งานทดลองภาพ: `output/research/image-tests/`
- เมื่อครบ 3 package ผ่าน QA → ส่งให้ STP ตั้งเวลา; ย้าย `ready-to-post/` → `scheduled/` เมื่อ STP แจ้งแล้วเท่านั้น
- เมื่อโพสต์จริงแล้ว: อัปเดต `published_index.json` + ย้าย `scheduled/` → `published/`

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
