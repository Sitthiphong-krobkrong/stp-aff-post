# stp-aff-post — Claude Code Instructions

## Mission
สร้างโพสต์ Facebook สำหรับ STP Picks affiliate โดยดึงสินค้าจาก Shopee, gen รูปใหม่ผ่าน ChatGPT, เตรียม caption + link พร้อมโพสต์

## Flow

```
1. SCRAPE   — Chrome MCP เข้า Shopee affiliate dashboard (login แล้ว) ดึงสินค้า+รูป+link
2. SELECT   — เลือกสินค้าที่เหมาะโพสต์ (commission, ยอดขาย, รูปสวย)
3. CAPTION  — คิด caption ภาษาไทย casual สไตล์ STP Picks สำหรับ FB post
4. IMAGE    — Claude ใช้ ChatGPT web ผ่าน Chrome MCP; Codex ใช้ `image_gen` โดยตรง
5. PACKAGE  — รวม รูปใหม่ + caption + affiliate link → พร้อมโพสต์
```

## Hard boundaries
- ห้ามโพสต์เองโดยไม่ได้รับอนุมัติจาก STP
- ห้าม invent ราคา, ค่าคอม, รีวิว, คุณสมบัติที่ไม่มีในข้อมูลต้นทาง
- ห้ามใช้รูปจาก listing โดยตรง — ต้อง gen รูปใหม่เสมอ
- ห้ามใส่ secret / password ในโค้ดหรือ commit
- ใน Claude Code ให้ใช้ ChatGPT web ผ่าน Chrome MCP; อย่าเรียก OpenAI API
- Codex ใช้ `image_gen` ได้โดยตรง ภาพที่ได้จะไม่ปรากฏในประวัติ ChatGPT web

## Caption rules
- ภาษาไทย casual ไม่เป็นทางการ
- ห้ามพูดราคาในโพสต์
- ห้ามอ้าง claim ที่ไม่มีหลักฐาน (ดีที่สุด, อันดับ 1, ขายดีที่สุด ฯลฯ)
- Hook จากคุณสมบัติจริงของสินค้า ไม่ใช่สำนวนสำเร็จรูป
- ใส่ affiliate link ท้ายโพสต์

## Image generation rules
- ส่งรูป original ให้เครื่องมือสร้างภาพของ agent ดูเป็น reference
- Claude Code: อัปโหลดรูปใน ChatGPT web ผ่าน Chrome MCP แล้วดาวน์โหลดภาพจากบทสนทนานั้น
- Codex: เรียก `image_gen` โดยแนบรูปอ้างอิง แล้ว copy ภาพจาก generated output เข้า `output/`
- บันทึก provider, prompt, source image, เวลาสร้าง และชื่อไฟล์ใน `image-generation.md`; ถ้า ChatGPT web มี conversation URL ให้บันทึกไว้ด้วย
- ก่อนสร้าง ให้เลือกและบันทึกว่าจะใช้รูปเดียวหรืออัลบั้ม 3–4 รูป พร้อมเหตุผลตาม `templates/image_generation.md`
- ถ้าทำชุด 4 ภาพ ให้สร้างเป็นภาพเดี่ยว 4 ไฟล์ของสินค้าเดียวกัน ไม่ใช่ภาพ collage
- ห้ามใช้รูป original โดยตรง (ลิขสิทธิ์ร้านค้า)
- ตรวจว่ารูปที่ gen สินค้าตรงกับของจริง ไม่บิดเบือน

## File structure
- `output/research/` — JSON ข้อมูลสินค้าที่ค้นพบ เก็บไว้คัดเลือกภายหลัง
- `output/research/candidates/<date>-<product>/` — สินค้าที่กำลังพิจารณา/ยังยืนยัน listing หรือลิงก์ไม่ครบ
- `output/research/image-tests/<date>-<product>/` — ภาพทดลองก่อนตัดสินใจทำโพสต์
- `output/ready-to-post/<date>-<product>/` — package ที่เตรียมแล้วและรอ STP review/โพสต์
- `output/published/<date>-<product>/` — package ที่โพสต์แล้ว เก็บพร้อม log/สถิติ
  - `product.json` — ข้อมูลสินค้าที่ดึงมา
  - `original/` — รูปจาก listing (reference เท่านั้น ห้ามโพสต์)
  - `generated/` — รูปที่ ChatGPT web หรือ Codex `image_gen` สร้างใหม่
  - `image-generation.md` — provenance และ prompt ของภาพ
  - `caption.txt` — caption สำหรับ FB post
  - `post.json` — package สำเร็จ (caption + image paths + link)
