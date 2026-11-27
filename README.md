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
2. เลือก + เขียน caption
3. เปิด ChatGPT gen รูปใหม่
4. เตรียม package ใน output/

STP ตรวจแล้วโพสต์เอง
