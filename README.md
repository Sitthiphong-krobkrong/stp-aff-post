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
  ทั้งสองทาง: สร้างภาพ UGC แยกเต็มเฟรม 4 รูป (รูปแรกเป็น Hero) และเก็บ prompt/provenance ใน image-generation.md
    |
    v
[Package — รอ review และโพสต์เอง]
  output/ready-to-post/<YYYY-MM-dd_HHmm>-<product>/
    ├── product.json     ข้อมูลสินค้า
    ├── original/        รูปจาก listing (reference)
    ├── generated/       รูปที่ ChatGPT web หรือ Codex image_gen สร้างใหม่
    ├── image-generation.md  prompt และที่มาของรูป
    ├── caption.txt      caption FB
    └── post.json        package สำเร็จ
    |
    v
[STP ตั้งเวลาโพสต์สามรอบ → STP ตรวจ scheduled posts ใน Facebook → Agent บันทึกผล]
```

## เป้าหมายรายวัน

- เตรียม 3 สินค้าเป็น 3 post packages ต่อวัน สำหรับรอบ 07:00, 12:00 และ 18:00 (เวลาไทย)
- หนึ่งรอบต่อหนึ่งสินค้า และระบุรอบเป้าหมายไว้ใน package
- Agent เตรียม package ที่ผ่าน QA ให้ครบทั้งสามรอบ แล้ว STP ตั้งเวลาและตรวจโพสต์ใน Facebook; หากพบปัญหา STP แก้หรือยกเลิกก่อนเผยแพร่

## Requirements

- Claude Code CLI + Chrome MCP extension (เมื่อใช้ Claude)
- Codex ที่เปิดใช้ `image_gen` (เมื่อใช้ Codex)
- Chrome login Shopee affiliate dashboard

ขอบเขตปัจจุบัน: Agent เตรียม package; STP ตั้งเวลาและตรวจ scheduled posts ใน Facebook ทั้งสองขั้นตอน ห้ามรายงานว่าตั้งเวลาแล้วหากยังไม่มีการยืนยันจาก Facebook หรือ STP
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

เมื่อใช้ Codex ให้ทำขั้นเลือกสินค้าและสร้าง affiliate link ตาม flow เดียวกัน แต่ใช้ `image_gen` สร้างภาพโดยตรง รูปจะไม่อยู่ใน ChatGPT web history; ให้เก็บภาพของ candidate ไว้ใน `output/research/candidates/YYYY-MM-dd/<item-id>-<product>/generated/` หรือ `output/research/image-tests/` สำหรับงานทดลองที่ยังไม่ผูก candidate เมื่อกำหนดรอบโพสต์และผ่าน QA แล้วจึงทำ package ใน `output/ready-to-post/YYYY-MM-dd_HHmm-<product>/generated/` พร้อมบันทึก prompt และแหล่งที่มาใน `image-generation.md`

ชื่อโฟลเดอร์ package ที่กำหนดรอบแล้วใช้วันและเวลารอบโพสต์ตามเวลาไทย (`Asia/Bangkok`) รูปแบบ `YYYY-MM-dd_HHmm-<product>`; package ที่ทำเสร็จแต่ยังรอรอบอยู่ที่ `ready-to-post/pending-slot/<item-id>-<product>/`. `research/candidates` ต้องไม่ซ้ำกับสินค้าที่มี package แล้ว; เมื่อเลือกทำ package แล้วหรือใช้ต่อไม่ได้ ให้ archive พร้อมเหตุผล

package ที่กำหนดรอบแล้วแต่ยังต้องตรวจภาพหรือ variant อยู่ใน `output/research/qa-pending/YYYY-MM-dd_HHmm-<product>/`; ย้ายไป `ready-to-post/` เฉพาะหลังผ่าน QA และพร้อมให้ STP ตั้งเวลาใน Facebook

รายละเอียดขั้นตอน เครื่องมือ และรูปแบบบันทึก provenance อยู่ใน [`templates/image_generation.md`](templates/image_generation.md)

ทุกโพสต์ใช้อัลบั้ม UGC แยกเต็มเฟรม 4 รูปเสมอ โดยรูปที่ 1 เป็น Hero เห็นสินค้าชัด รูปที่ 2–4 เป็นมุมหรือรายละเอียดที่ยืนยันได้จากสินค้าเดียวกัน บันทึกหน้าที่ของแต่ละรูป prompt และแหล่งอ้างอิงใน `image-generation.md`; ถ้าสร้างภาพที่ตรงกับสินค้าได้ไม่ครบ ให้คงสถานะรอตรวจ ไม่เติมจำนวนด้วยภาพ listing หรือภาพที่ไม่ผ่าน QA

หลังสร้างภาพหลัก 4 รูป ให้ทำภาพรวมเสริมอีก 2 ไฟล์จากภาพชุดเดียวกันตามลำดับอัลบั้ม: `combined-preview.png` (ตาราง 2×2 ไม่มีข้อความ) และ `combined-preview-with-callouts.png` (ตาราง 2×2 พร้อมคำกำกับสั้นตาม `output/แนวทาง.png`) ทั้งสองไฟล์เป็นภาพ preview สำหรับตรวจงาน ไม่อยู่ในลำดับอัปโหลด Facebook และต้องตรวจความตรงกับภาพหลักก่อนส่งงาน

ค่าเริ่มต้นให้เลือกของใช้ในบ้าน/ของใช้ทั่วไปก่อน ไม่เลือกอาหารเว้นแต่ STP ขอโดยตรง และต้องเทียบทั้ง item ID กับชนิดสินค้าใน `output/published/` เพื่อกันการทำสินค้าชนิดเดิมหรือใกล้เคียงซ้ำ

ทุกโพสต์ใหม่ต้องใช้ Sub ID ใหม่ โดยใส่ ID ใน Shopee ตอนกด Get Link; การเติม ID ลงใน package ภายหลังไม่ทำให้ลิงก์เดิมเริ่มติดตามย้อนหลัง ใช้ Advanced Sub_id สองช่อง: ช่อง 1 `STPPicks`, ช่อง 2 `<ชื่อสินค้าอังกฤษแบบติดกัน>FB<YYYYMMDD>` เช่น `STPPicks` + `CatBedFB20261129` ซึ่งรายงานคลิกจะแสดงเป็น `STPPicks-CatBedFB20261129` (และอาจมี `-` ต่อท้ายสำหรับช่องที่เว้นว่าง) แต่ละช่องใช้เฉพาะอักษรอังกฤษและตัวเลข ไม่พิมพ์ `-` ลงในช่อง ให้เก็บทั้ง `sub_id_fields` และ `sub_id` ที่รายงานแสดงใน package

การค้นหาเก็บข้อมูลและรูปอ้างอิงไว้ใน `output/research/`; สินค้าที่กำลังพิจารณาใช้ `output/research/candidates/YYYY-MM-dd/<item-id>-<product>/` โดยวันที่คือวันที่เริ่มค้นข้อมูลตามเวลาไทย ไม่ใช่วันโพสต์ เก็บภาพที่สร้างสำหรับสินค้านั้น, caption draft และ `image-generation.md` ไว้ใน candidate เดียวกัน; `output/research/image-tests/` ใช้เฉพาะงานทดลองที่ยังไม่ผูกกับ candidate ที่เลือกทำโพสต์ ตรวจ item ID ซ้ำข้ามโฟลเดอร์วันที่, DB, ready และ published ก่อนเพิ่ม เมื่อค้นต่อให้ใช้โฟลเดอร์เดิม เมื่อเลือกสินค้าไปทำ package, พบ item ซ้ำ หรือใช้ต่อไม่ได้ ให้ย้ายบันทึกไป `output/research/archive/` พร้อมเหตุผล; เมื่อกำหนดวัน/เวลาโพสต์และผ่าน QA แล้วจึงสร้าง `output/ready-to-post/YYYY-MM-dd_HHmm-<product>/`; หลังโพสต์ให้ย้ายทั้ง package ไป `output/published/` พร้อมอัปเดต DB และ posting log

STP ตั้งเวลาและตรวจโพสต์ใน Facebook; Agent บันทึกผลหลัง STP แจ้ง
