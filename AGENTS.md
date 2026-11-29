# Agent Instructions — STP Affiliate Post Generator

## Mission
ดึงสินค้าจาก Shopee affiliate dashboard, สร้างรูปใหม่ด้วยเครื่องมือที่ตรงกับ agent, เตรียม FB post package พร้อมให้ STP อนุมัติ

## Hard boundaries
- ห้ามโพสต์ Facebook โดยอัตโนมัติ — เตรียม package เท่านั้น รอ STP อนุมัติ
- ห้ามใช้รูป listing โดยตรง — gen รูปใหม่ทุกครั้ง
- ห้าม scrape endpoint ที่ไม่ได้รับอนุญาตจาก Shopee
- ห้าม invent ข้อมูลสินค้าที่ไม่มีในต้นทาง
- ห้ามใส่ secret ในโค้ดหรือ commit
- ไม่ deploy, publish, merge โดยไม่ได้รับอนุมัติ

## Workflow
1. ใช้ browser ที่เชื่อมต่อและ login Shopee affiliate dashboard ไว้แล้ว (Claude ใช้ Chrome MCP; Codex ใช้ browser/UI control ที่ session นี้เปิดให้)
   - ถ้า Codex เข้า browser session ไม่ได้ ให้ใช้ข้อมูลใน DB/`output/research/` และระบุวันที่ข้อมูล ห้ามอ้างว่าเป็นข้อมูลสด
2. ดึงข้อมูลสินค้า: ชื่อ, รูป, link, commission, ยอดขาย
3. เลือกสินค้าที่เหมาะ → เขียน caption
4. ตัดสินใจจากข้อมูลต้นทางก่อนว่าจะใช้รูปเดียวหรืออัลบั้ม 3–4 รูป แล้วบอกเหตุผลกับ STP
5. สร้างรูปตามเครื่องมือของ agent:
   - Claude Code: Chrome MCP เปิด ChatGPT web → upload รูปอ้างอิง → สร้างและดาวน์โหลดรูป
   - Codex: ใช้ `image_gen` พร้อมรูปอ้างอิง → copy ไฟล์ผลลัพธ์เข้า `output/`
6. บันทึกจำนวนภาพที่เลือก เหตุผล prompt เครื่องมือ รูปต้นทาง และไฟล์ผลลัพธ์ใน `image-generation.md`
7. แยกไฟล์ตามสถานะงาน:
   - สินค้าที่กำลังคัดเลือก/ยังยืนยัน listing หรือ affiliate link ไม่ครบ: `output/research/candidates/`
   - package ที่เตรียมเสร็จและรอ STP review/โพสต์: `output/ready-to-post/`
   - package ที่โพสต์แล้ว: `output/published/`
   - งานทดลองภาพ: `output/research/image-tests/`
   - หลัง STP แจ้งว่าโพสต์แล้ว ให้อัปเดต DB/posting log และย้าย package จาก `ready-to-post/` ไป `published/`; ถ้ายังไม่มี URL/ID ให้บันทึกว่าได้รับแจ้งจาก STP และเว้นค่าที่ไม่ทราบไว้

รายละเอียดและความต่างของแต่ละเครื่องมืออยู่ใน `templates/image_generation.md`

## Image album requirements
- อัลบั้มต้องเป็นภาพแยกเต็มเฟรม 3–4 ภาพ ห้ามทำเป็น collage
- คุมฉากให้อยู่ในห้อง/สถานที่เดียวกัน โดยใช้จุดสังเกตฉาก แสง และโทนสีชุดเดียวกันตลอดอัลบั้ม เปลี่ยนมุมกล้อง ครอป หรือมุมสินค้าแทนการย้ายฉาก
- ถ้ามีคนหรือสัตว์ซ้ำในหลายภาพ ต้องเป็นตัวเดิมที่จำแนกได้จากลักษณะเดิม เช่น สี/ลายขนและใบหน้า เปลี่ยนได้เฉพาะท่าทางหรือมุมภาพ
- รักษารูปร่าง สี วัสดุ และรายละเอียดที่เห็นได้ของสินค้าให้ตรงกับภาพอ้างอิง ห้ามเติมคุณสมบัติที่ไม่มีหลักฐาน
- ถ้ามีเหตุผลจำเป็นต้องใช้หลายฉาก ให้บันทึกเหตุผลไว้ใน `image-generation.md`

## Engineering
- ทำตาม pattern ที่มีอยู่ใน repo
- Naming ตาม convention ของภาษานั้นๆ
- คำนึงถึง clean code, security
- Test ก่อน commit
