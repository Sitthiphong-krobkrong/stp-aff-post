# stp-aff-post

ระบบเตรียมโพสต์ Facebook สำหรับ STP Picks affiliate — ดึงสินค้าจาก Shopee, gen รูปใหม่, เขียน caption, เตรียม package พร้อมโพสต์

## Flow

```text
[Claude + Chrome MCP หรือ Codex + browser ที่เชื่อมต่อ]
  เข้า Shopee dashboard → เก็บข้อมูลสินค้าที่สนใจไว้ใน DB และ output/research/
    |
    v
[คัดเลือกมาทำโพสต์]
  สร้าง Sub ID + affiliate link → เขียน caption ภาษาไทย
    |
    v
[สร้างภาพตาม agent]
  Claude: Chrome MCP → ChatGPT web → upload รูปอ้างอิง → generate/download
  Codex: image_gen → แนบรูปอ้างอิง → copy generated file เข้า output/
  ทั้งสองทาง: เก็บ prompt และ provenance ใน image-generation.md
    |
    v
[Package — รอ review และโพสต์เอง]
  output/ready-to-post/<date>-<product>/
    ├── product.json     ข้อมูลสินค้า
    ├── original/        รูปจาก listing (reference)
    ├── generated/       รูปที่ ChatGPT web หรือ Codex image_gen สร้างใหม่
    ├── image-generation.md  prompt และที่มาของรูป
    ├── caption.txt      caption FB
    └── post.json        package สำเร็จ
    |
    v
[STP review + อนุมัติ → โพสต์ FB เอง → ย้าย package ไป output/published/]
```

## Requirements

- Claude Code CLI + Chrome MCP extension (เมื่อใช้ Claude)
- Codex ที่เปิดใช้ `image_gen` (เมื่อใช้ Codex)
- Chrome login Shopee affiliate dashboard
- Chrome login ChatGPT (สำหรับ workflow ของ Claude เท่านั้น)

## Usage

เปิด Claude Code หรือ Codex ใน project directory แล้วสั่ง:

```
สร้างโพสต์จาก Shopee dashboard
```

เมื่อใช้ Claude จะ:
1. เปิด Chrome เข้า Shopee ดึงสินค้า
2. เก็บสินค้าที่สนใจไว้ในฐานข้อมูลและ `output/research/` เพื่อคัดเลือกภายหลัง โดยยังไม่สร้างโฟลเดอร์โพสต์
3. เมื่อเลือกสินค้าทำโพสต์ ค่อยสร้าง Sub ID และ Affiliate link ใน Shopee > ลิงก์ที่กำหนดเอง
4. เขียน caption โดยใช้ลิงก์ที่สร้างพร้อม Sub ID
5. เปิด ChatGPT ผ่าน Chrome MCP เพื่อสร้างและดาวน์โหลดรูป แล้วบันทึก prompt และ conversation URL ใน `image-generation.md`
6. เตรียม package ใน `output/ready-to-post/`

เมื่อใช้ Codex ให้ทำขั้นเลือกสินค้าและสร้าง affiliate link ตาม flow เดียวกัน แต่ใช้ `image_gen` สร้างภาพโดยตรง รูปจะไม่อยู่ใน ChatGPT web history; ให้ copy ไฟล์ที่ tool สร้างเข้า `output/research/image-tests/` สำหรับงานทดลอง หรือ `output/ready-to-post/<date>-<product>/generated/` สำหรับ package ที่เลือกแล้ว พร้อมบันทึก prompt และแหล่งที่มาใน `image-generation.md`

รายละเอียดขั้นตอน เครื่องมือ และรูปแบบบันทึก provenance อยู่ใน [`templates/image_generation.md`](templates/image_generation.md)

ก่อนสร้างภาพ ให้ agent แนะนำว่าจะใช้ภาพเดียวหรืออัลบั้ม 3–4 ภาพ พร้อมเหตุผลจากข้อมูลและรูปอ้างอิงของสินค้านั้น บันทึกตัวเลือกไว้ใน `image-generation.md`; ผู้ใช้เปลี่ยนจำนวนก่อนทำ package ได้

ทุกโพสต์ใหม่ต้องใช้ Sub ID ใหม่ โดยใส่ ID ใน Shopee ตอนกด Get Link; การเติม ID ลงใน package ภายหลังไม่ทำให้ลิงก์เดิมเริ่มติดตามย้อนหลัง

การค้นหาเก็บข้อมูลและรูปอ้างอิงไว้ใน `output/research/`; สินค้าที่กำลังพิจารณาใช้ `output/research/candidates/`; เมื่อยืนยันสินค้าและเตรียม package แล้วจึงสร้าง `output/ready-to-post/<date>-<product>/`; หลังโพสต์ให้ย้ายทั้ง package ไป `output/published/<date>-<product>/` พร้อมอัปเดต DB และ posting log

STP ตรวจแล้วโพสต์เอง
