# Workflow ปัจจุบัน: เตรียมโพสต์ Affiliate

AG = Agent, HM = คน (STP)

```mermaid
sequenceDiagram
    participant AG as AG (Agent)
    participant HM as HM (STP)
    participant FB as Facebook

    Note over AG: ค้นสินค้า ตรวจข้อมูล ทำภาพ UGC 4 รูป
    alt ตรวจไม่ผ่าน
        Note over AG: เก็บเป็น candidate และบันทึกสิ่งที่ค้าง
    else ตรวจผ่าน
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

1. AG เก็บสินค้าที่ยังไม่เลือกใน `output/research/candidates/`; package ที่ทำแล้วแต่ภาพหรือ variant ยังไม่ผ่านอยู่ใน `output/research/qa-pending/` และยังไม่ส่งให้ HM ตั้งเวลา
2. AG ส่งแพ็กเกจจาก `output/ready-to-post/` ให้ HM หลังตรวจข้อมูลสินค้า ภาพ UGC 4 รูป (รูปแรกเป็น Hero) แคปชัน ลิงก์ และความซ้ำครบแล้ว
3. HM ทำทั้ง **การตั้งเวลาโพสต์** และ **การตรวจ scheduled post ใน Facebook** ก่อนเผยแพร่ หากพบผิด HM แก้หรือยกเลิกใน Facebook
4. หลังโพสต์ HM แจ้งผลให้ AG; AG บันทึกข้อมูลที่ทราบจริงใน DB และ posting log แล้วจึงย้ายแพ็กเกจไป `output/published/`

รอบเป้าหมาย: 07:30, 12:30 และ 18:30 ตามเวลา `Asia/Bangkok` อย่างละหนึ่งสินค้า
