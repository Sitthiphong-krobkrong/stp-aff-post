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
        Note over AG: เก็บเป็น candidate/qa-pending<br/>บันทึกสิ่งที่ค้างและแจ้ง STP
    else ตรวจผ่าน
        Note over AG: ทำภาพ UGC 4 รูปและตรวจลิงก์/variant<br/>ผ่านทุก gate ก่อนย้าย ready-to-post
        AG->>HM: ส่งแพ็กเกจ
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

1. AG เริ่มด้วย `python3 scripts/pipeline.py status` และ DB/`output/research/`; ใช้ CLI หรือ browser แบบ headless/background ที่ไม่เปิดหรือสลับหน้าเว็บบนจอ STP เท่านั้น ทั้ง Codex และ Claude ทำตามกติกานี้ หาก session Affiliate ใช้เบื้องหลังไม่ได้ ให้บันทึกสิ่งที่ขาดและแจ้ง STP ไม่เปิดเว็บแบบมีหน้าต่างเป็นทางสำรอง เว้นแต่ STP สั่งครั้งนั้นชัดเจน
2. AG เก็บสินค้าที่ยังไม่เลือกใน `output/research/candidates/`; package ที่ยังไม่ผ่านการตรวจภาพ, variant, ค่าคอม หรือ short link ใน browser เบื้องหลังอยู่ใน `output/research/qa-pending/` และยังไม่ส่งให้ HM ตั้งเวลา
3. AG ส่งแพ็กเกจจาก `output/ready-to-post/` ให้ HM หลังตรวจข้อมูลสินค้า ภาพ UGC 4 รูป (รูปแรกเป็น Hero) แคปชัน ลิงก์ และความซ้ำครบแล้ว
4. HM ทำทั้ง **การตั้งเวลาโพสต์** และ **การตรวจ scheduled post ใน Facebook** ก่อนเผยแพร่ หากพบผิด HM แก้หรือยกเลิกใน Facebook
5. หลังโพสต์ HM แจ้งผลให้ AG; AG บันทึกข้อมูลที่ทราบจริงใน DB และ posting log แล้วจึงย้ายแพ็กเกจไป `output/published/`

รอบเป้าหมาย: 07:00, 12:00 และ 18:00 ตามเวลา `Asia/Bangkok` อย่างละหนึ่งสินค้า
