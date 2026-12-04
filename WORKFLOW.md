# Workflow ปัจจุบัน: เตรียมโพสต์ Affiliate

AG = Agent, HM = คน (STP)

```mermaid
sequenceDiagram
    participant AG as AG (Agent)
    participant HM as HM (STP)
    participant FB as Facebook

    Note over AG: เริ่มจาก pipeline status และข้อมูลในเครื่อง
    Note over AG: ตรวจข้อมูลสดด้วย CLI หรือ browser เบื้องหลังเท่านั้น<br/>ไม่เปิดหรือสลับหน้าเว็บบนจอ STP

    alt เข้าถึง session Affiliate เบื้องหลังไม่ได้ หรือ QA ไม่ผ่าน
        Note over AG: เก็บเป็น 02-candidates หรือ 03-qa-pending<br/>บันทึกสิ่งที่ค้างและแจ้ง STP
    else ตรวจผ่าน
        Note over AG: 1. resize listing ref → 512×512
        Note over AG: 2. image_gen: 01-hero (seq)
        Note over AG: 3. image_gen: 02, 03, 04 (parallel)
        Note over AG: 4. combined_preview.py → combined-preview.png (QA)
        Note over AG: 5. overlay.py: copy 4 รูป + วาด callout → 4-text รูป
        Note over AG: 6. ตรวจลิงก์/variant ผ่านทุก gate → ready-to-post
        AG->>HM: ส่งแพ็กเกจ (4 รูปที่มี text)
        HM->>FB: ตั้งเวลาโพสต์
        FB-->>HM: ยืนยันเวลา
        HM->>FB: ตรวจโพสต์ก่อนเผยแพร่
        opt พบข้อผิดพลาด
            HM->>FB: แก้ไขหรือยกเลิก
        end
        alt เผยแพร่แล้ว
            FB-->>HM: โพสต์ตามเวลา
            HM-->>AG: แจ้งผลโพสต์
            Note over AG: บันทึก DB และย้ายไป published
        else ยกเลิก
            HM-->>AG: แจ้งผลยกเลิก
            Note over AG: บันทึกสถานะยกเลิก
        end
    end
```

## จุดส่งต่องาน

1. AG เริ่มด้วย `python3 scripts/pipeline.py status` และ DB/`output/research/`; ใช้ CLI หรือ browser แบบ headless/background ที่ไม่เปิดหรือสลับหน้าเว็บบนจอ STP เท่านั้น หาก session Affiliate ใช้เบื้องหลังไม่ได้ ให้บันทึกสิ่งที่ขาดและแจ้ง STP
2. AG เก็บสินค้าที่ยังไม่เลือกใน `output/research/02-candidates/`; package ที่ยังไม่ผ่านการตรวจอยู่ใน `output/research/03-qa-pending/` และยังไม่ส่งให้ HM ตั้งเวลา
3. **Image generation:** resize listing ref เป็น 512×512 → gen `01-hero` ก่อน (1 call) → gen `02`, `03`, `04` พร้อมกัน (parallel, 3 calls) → รวม 2 round trips; ทุก call ใช้ ref-512 เป็น reference
4. **Overlay:** copy 4 รูป clean → `scripts/overlay.py` วาด callout ภาษาไทย casual (font Mali-Italic/Sriracha, สไตล์ `output/แนวทาง.png`) → ได้ 4 รูปที่มี text สำหรับโพสต์; callout text มาจาก `post.json`; รูป clean เก็บไว้เป็น backup
5. AG ส่งแพ็กเกจจาก `output/ready-to-post/` ให้ HM หลังตรวจข้อมูลสินค้า ภาพ 4 รูป (มี text) แคปชัน ลิงก์ และความซ้ำครบแล้ว
6. HM ทำทั้ง **การตั้งเวลาโพสต์** และ **การตรวจ scheduled post ใน Facebook** ก่อนเผยแพร่
7. หลังโพสต์ HM แจ้งผลให้ AG; AG บันทึกข้อมูลใน DB และย้ายแพ็กเกจไป `output/published/`

## โครงสร้าง research folders

```
output/research/
├── 00-archive/     — จบแล้ว (ใช้แล้ว/ซ้ำ/ตกรอบ)
├── 01-scrapes/     — raw data จาก scrape ยังไม่ตรวจ
├── 02-candidates/  — กำลังตรวจ/เลือก
└── 03-qa-pending/  — package เสร็จแล้ว รอ QA
```

> **หมายเหตุ:** ชื่อโฟลเดอร์ใน repo ยังเป็นชื่อเก่า (ไม่มี prefix) — รอ rename พร้อมอัปเดต path ใน scripts

รอบเป้าหมาย: 07:00, 12:00 และ 18:00 ตามเวลา `Asia/Bangkok` อย่างละหนึ่งสินค้า
