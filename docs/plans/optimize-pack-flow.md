# Optimize pack flow (DRAFT, STP reviews later)

สถานะ: draft จากผลทดสอบ ba-v1 มู่ลี่ PVC 21-22 ธ.ค.

## เป้าหมาย
- 15 นาที/pack (ทำงานจริง ไม่นับรอก STP)
- STP ตอบ 2 ครั้ง/pack (callout + OK)
- Claude <= 10%/สัปดาห์, Codex ~1.5%/pack

## P1 gen by edit
- gen_images.py: gen ใบ 1 ครั้งเดียว แล้ว edit ใบ 2-4 ขนานจากใบ 1
- codex exec ปิด stdin (แก้แล้ว 74ab8cb), timeout 150 วิ, หยุดหลังค้าง 2 ครั้ง
- เลิกใช้ room plate; prompt แบบความสัมพันธ์ ("มู่ลี่พอดีกรอบหน้าต่าง") ไม่ใช้ cm
- brief เพิ่มฟิลด์ "used for what" (ใช้ทำอะไร)
- Done: 1 pack gen <= 5 นาที ไม่ต้องแก้มือ

## P2 QA ก่อนถึง STP
- script เช็ค bbox ที่เปลี่ยนต้องอยู่ในกรอบหน้าต่างของใบ 1
- checklist ขนาดมือ/คนเทียบสินค้า
- ปิด near_duplicate สำหรับ layout edit
- Done: ไม่มีรูปถูกปฏิเสธเรื่องสัดส่วน/มือ

## P3 callout + preview รอบเดียว
- เสนอ callout 3 ชุดเต็มพร้อมกัน (rule v2 + ตัวอย่างที่ STP เลือก 4 ชุดใน rules/qa-package.md)
- วางลูกศรอัตโนมัติ เลี่ยงสินค้า/มือ
- ดึง offer และลิงก์ -V ครั้งเดียวตอนเริ่ม batch
- Done: STP เลือก callout + OK เท่านั้น

## P4 Reel
- ต่อคลิปแบบ result-first (result > problem > Flow clip > result+link)
- merge feat/ba-brief-v2 เข้า main (ถาม STP ก่อน)

## วัดผล
วัดทุก phase บน 1 pack จริง (เวลา + Codex %). ลำดับ: P1 > test > P2 > P3 > batch test 26-27 ธ.ค. > P4

## baseline จากเทสต์มู่ลี่ (21-22 ธ.ค.)
- Codex ~14% -> ~29% weekly ภายใน ~1.5 ชม. (รวม call ค้าง) ; gen 4 ใบที่ผ่านใช้ ~2.5 นาที
- สาเหตุเสียเวลา: สัดส่วนเพี้ยน 3 รอบ, stdin ค้าง, callout เปลี่ยนหลายรอบ
