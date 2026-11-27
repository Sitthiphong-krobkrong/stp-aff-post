# stp-aff-post — Claude Code Instructions

## Mission
สร้างโพสต์ Facebook สำหรับ STP Picks affiliate โดยดึงสินค้าจาก Shopee, gen รูปใหม่ผ่าน ChatGPT, เตรียม caption + link พร้อมโพสต์

## Flow

```
1. SCRAPE   — Chrome MCP เข้า Shopee affiliate dashboard (login แล้ว) ดึงสินค้า+รูป+link
2. SELECT   — เลือกสินค้าที่เหมาะโพสต์ (commission, ยอดขาย, รูปสวย)
3. CAPTION  — คิด caption ภาษาไทย casual สไตล์ STP Picks สำหรับ FB post
4. IMAGE    — Chrome MCP เปิด ChatGPT web ส่งรูปเดิมให้ GPT gen รูปใหม่เลียนแบบ
5. PACKAGE  — รวม รูปใหม่ + caption + affiliate link → พร้อมโพสต์
```

## Hard boundaries
- ห้ามโพสต์เองโดยไม่ได้รับอนุมัติจาก STP
- ห้าม invent ราคา, ค่าคอม, รีวิว, คุณสมบัติที่ไม่มีในข้อมูลต้นทาง
- ห้ามใช้รูปจาก listing โดยตรง — ต้อง gen รูปใหม่เสมอ
- ห้ามใส่ secret / password ในโค้ดหรือ commit
- ไม่ใช้ OpenAI API key — ใช้ ChatGPT web ผ่าน Chrome MCP เท่านั้น

## Caption rules
- ภาษาไทย casual ไม่เป็นทางการ
- ห้ามพูดราคาในโพสต์
- ห้ามอ้าง claim ที่ไม่มีหลักฐาน (ดีที่สุด, อันดับ 1, ขายดีที่สุด ฯลฯ)
- Hook จากคุณสมบัติจริงของสินค้า ไม่ใช่สำนวนสำเร็จรูป
- ใส่ affiliate link ท้ายโพสต์

## Image generation rules
- ส่งรูป original ให้ ChatGPT ดูเป็น reference
- Prompt ให้ gen รูปใหม่ที่แสดงสินค้าเดียวกันแต่เป็นรูปใหม่
- ห้ามใช้รูป original โดยตรง (ลิขสิทธิ์ร้านค้า)
- ตรวจว่ารูปที่ gen สินค้าตรงกับของจริง ไม่บิดเบือน

## File structure
- `output/<date>-<product>/` — โฟลเดอร์แต่ละโพสต์
  - `product.json` — ข้อมูลสินค้าที่ดึงมา
  - `original/` — รูปจาก listing (reference เท่านั้น ห้ามโพสต์)
  - `generated/` — รูปที่ GPT gen ใหม่
  - `caption.txt` — caption สำหรับ FB post
  - `post.json` — package สำเร็จ (caption + image paths + link)
