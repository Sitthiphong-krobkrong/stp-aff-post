# stp-aff-post

ระบบเตรียมโพสต์ Facebook สำหรับ STP Picks affiliate — ดึงสินค้าจาก Shopee, gen รูปใหม่, เขียน caption, เตรียม package พร้อมโพสต์

## Flow

```text
[Claude + Chrome MCP]
  เข้า Shopee dashboard → ดึงสินค้า + รูป + link
    |
    v
[Claude]
  เลือกสินค้า → เขียน caption ภาษาไทย
    |
    v
[Claude + Chrome MCP → ChatGPT web]
  upload รูปเดิม → GPT gen รูปใหม่เลียนแบบ → save
    |
    v
[Package]
  output/<date>-<product>/
    ├── product.json     ข้อมูลสินค้า
    ├── original/        รูปจาก listing (reference)
    ├── generated/       รูปที่ GPT gen ใหม่
    ├── caption.txt      caption FB
    └── post.json        package สำเร็จ
    |
    v
[STP review + อนุมัติ → โพสต์ FB เอง]
```

## Requirements

- Claude Code CLI + Chrome MCP extension
- Chrome login Shopee affiliate dashboard
- Chrome login ChatGPT (Plus account)

## Usage

เปิด Claude Code ใน project directory แล้วสั่ง:

```
สร้างโพสต์จาก Shopee dashboard
```

Claude จะ:
1. เปิด Chrome เข้า Shopee ดึงสินค้า
2. เลือกสินค้าและสร้าง Sub ID เฉพาะโพสต์
3. นำ Sub ID ไปสร้าง Affiliate link ใน Shopee > ลิงก์ที่กำหนดเอง แล้วกรอกลิงก์กลับในหน้าเลือกสินค้า
4. เขียน caption โดยใช้ลิงก์ที่สร้างพร้อม Sub ID
5. เปิด ChatGPT gen รูปใหม่
6. เตรียม package ใน output/ พร้อมบันทึก Sub ID

ทุกโพสต์ใหม่ต้องใช้ Sub ID ใหม่ โดยใส่ ID ใน Shopee ตอนกด Get Link; การเติม ID ลงใน package ภายหลังไม่ทำให้ลิงก์เดิมเริ่มติดตามย้อนหลัง

STP ตรวจแล้วโพสต์เอง
