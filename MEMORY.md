# Shared Agent Memory — STP Picks

ไฟล์นี้ใช้ร่วมกันระหว่าง Claude Code และ Codex
**อ่านทุกครั้งที่เริ่ม session** และ**อัปเดตเมื่อเรียนรู้สิ่งใหม่**

---

## Workflow

- โพสต์วันละ 3 รอบ: 07:00, 12:00, 18:00 (`Asia/Bangkok`) — 1 สินค้าต่อรอบ
- ทุกวันต้องมี package ครบ 3 รอบพร้อมก่อนถึงวันโพสต์; ถ้าไม่ครบให้ flag STP ทันที

## Image generation

- ใช้ **Codex `image_gen`** สำหรับภาพทั้งหมด — 4 UGC + combined-preview-with-callouts
- Claude Code ใช้ ChatGPT web ผ่าน Chrome MCP ได้เป็นทางเลือก แต่ Codex ให้ผลดีกว่า
- `combined-preview.png` (grid เปล่า) ใช้ `scripts/combined_preview.py`
- `combined-preview-with-callouts.png` ใช้ Codex `image_gen` (ส่ง combined-preview.png + labels)
- ถ้าดาวน์โหลดรูปจาก ChatGPT web: ใช้ **canvas trick** ตรงๆ อย่าลองวิธีอื่นก่อน (เปลือง token)
- ภาพต้องเป็น UGC style เสมอ — casual smartphone photo, ไม่ดู AI, ไม่ใช้ studio/lifestyle

## QA gates

- Agent ต้องตรวจ affiliate link destination เองก่อน ready-to-post ทุกครั้ง — ห้ามปล่อยให้ STP ตรวจ
- บันทึกผลตรวจลง `product.json` (`affiliate_link_destination_check`)

## Token efficiency

- เน้น CLI/background ก่อนเสมอ เปิด browser UI เฉพาะเมื่อจำเป็น
- ลด screenshot ให้น้อยที่สุด

## Agent coordination

- เมื่อเพิ่มหรือแก้ rule ใดๆ ต้องอัปเดต **ทั้ง AGENTS.md + CLAUDE.md + MEMORY.md** พร้อมกันเสมอ
