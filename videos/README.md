# STP Picks — Video Production

- Version: 1.0
- Updated: 2026-12-06
- Status: Active
- Production Mode: Manual / Human-operated
- Video Engine: Google Flow
- Project: stp-aff-post

## 1. Objective

สร้างวิดีโอสินค้า Affiliate จากภาพสินค้า 4 ภาพที่ได้จากระบบ stp-aff-post โดยใช้ Universal Video Prompt เดียวกันสำหรับสินค้าหลากหลายประเภท

ลดระยะเวลาและความซับซ้อนในการผลิตวิดีโอ โดยไม่ต้องพัฒนาระบบ Video Generation เพิ่มเติมในระยะนี้

## 2. Current Scope

ระบบ stp-aff-post รับผิดชอบการเตรียมสินค้า ภาพ และคอนเทนต์ตาม Workflow เดิม

การสร้างวิดีโอผ่าน Google Flow ดำเนินการโดย Human ทั้งหมด

- Manual image upload
- Manual prompt input
- Manual video generation
- Manual quality review
- Manual video download
- Human-controlled publishing

No video generation automation is required at this stage.

## 3. Reference Images

สินค้าหนึ่งรายการใช้ภาพที่สร้างจากระบบจำนวน 4 ภาพ ตามลำดับ

| Order | Image | Purpose |
|---|---|---|
| 01 | Hero | ภาพหลักของสินค้า |
| 02 | Detail | รายละเอียดสินค้า |
| 03 | Lifestyle | สินค้าในสภาพแวดล้อม |
| 04 | Context | ขนาดหรือบริบทการใช้งาน |

Recommended filenames:

- 01-hero.png
- 02-close-up.png
- 03-wide-angle.png
- 04-context.png

Do not upload the combined preview image as an additional reference.

## 4. Manual Video Production Workflow

1. เลือกสินค้าที่มีภาพพร้อมใช้งาน
2. ตรวจสอบภาพสินค้าทั้ง 4 ภาพ
3. เปิด Google Flow
4. อัปโหลดภาพทั้ง 4 ตามลำดับ
5. คัดลอก Master Prompt จาก UNIVERSAL_VIDEO_PROMPT.md
6. ตั้งค่า Aspect Ratio เป็น 9:16
7. ตรวจสอบจำนวน Credits ที่ต้องใช้
8. Generate วิดีโอหนึ่งครั้ง
9. ตรวจสอบความถูกต้องของวิดีโอ
10. ดาวน์โหลดวิดีโอที่ผ่านการตรวจสอบ
11. เตรียมคอนเทนต์สำหรับเผยแพร่

## 5. Generation Settings

| Parameter | Value |
|---|---|
| Engine | Google Flow |
| Reference Images | 4 |
| Prompt | Universal Master Prompt |
| Generation | Single request |
| Output Count | 1 preferred |
| Aspect Ratio | 9:16 |
| Style | Cinematic Lifestyle Product Commercial |
| Transition | Clean cinematic cuts |

Model, duration, and resolution depend on available settings and generation cost.

## 6. Master Prompt Policy

- ใช้ Prompt กลางชุดเดียวกันทุกสินค้า
- ไม่ต้องเปลี่ยนชื่อสินค้าภายใน Prompt
- เปลี่ยนเฉพาะภาพอ้างอิง
- ไม่สร้าง Prompt แยกตามสินค้าโดยไม่จำเป็น
- หลีกเลี่ยง Slideshow Effect
- รักษารายละเอียดสินค้าให้ตรงกับภาพอ้างอิง

See: UNIVERSAL_VIDEO_PROMPT.md

## 7. Product Selection

เน้นสินค้าที่สามารถนำเสนอผ่านรูปลักษณ์ ดีไซน์ วัสดุ และบริบทการใช้งาน โดยไม่จำเป็นต้องสาธิตประสิทธิภาพจริง

See: PRODUCT_SELECTION.md

## 8. Credit Management

Observed on 2026-12-06:

- Daily credit allocation inferred from account activity: 50 credits
- Observed generation charges: 12–24 credits
- Daily refresh indicated by account activity

Operating guidelines:

- ตรวจสอบเครดิตก่อน Generate
- สร้างหนึ่ง Output ต่อครั้ง
- หลีกเลี่ยงการ Generate ซ้ำโดยไม่จำเป็น
- เลือกสินค้าที่เหมาะกับ Universal Prompt
- ไม่จำเป็นต้องอัปเกรดแพ็กเกจในระยะทดลอง

## 9. Human Quality Checklist

- [ ] สินค้าตรงรุ่นและสี
- [ ] รูปทรงและสัดส่วนไม่ผิดเพี้ยน
- [ ] โลโก้และรายละเอียดสินค้าถูกต้อง
- [ ] การเคลื่อนกล้องเป็นธรรมชาติ
- [ ] วิดีโอไม่เหมือน Slideshow
- [ ] ไม่มีการจำลองคุณสมบัติสินค้าที่ไม่ได้รับการยืนยัน
- [ ] ไม่มีวัตถุหรือฉากที่ไม่เกี่ยวข้อง
- [ ] วิดีโอเป็นแนวตั้ง 9:16
- [ ] ตรวจสอบสิทธิ์การใช้สื่อแล้ว
- [ ] ผ่าน Human Approval

## 10. Publishing

ใช้วิดีโอต้นฉบับเดียวกันกับหลายแพลตฟอร์ม

- Facebook Reels
- TikTok
- Shopee Video

Facebook initial schedule:

- 18:00 — Photo Post
- 20:00 — Reels

Publishing schedule is experimental and subject to actual performance data.

## 11. POC Status

- Product: NICRON B22 Flashlight
- Engine: Google Flow
- Input: 4 reference images
- Method: Single multi-shot generation
- Result: Positive user feedback

Universal prompt validation across multiple product categories is ongoing.

## 12. Out of Scope

The following features are not required in the current phase:

- Google Flow API integration
- Automated image upload
- Automated video generation
- Automated video download
- Video generation queue
- Automated credit management
- Automated video quality validation
- Automated publishing

## 13. Agent Instructions

- Treat video production as a manual workflow.
- Preserve the existing application.
- Do not implement video automation unless explicitly requested.
- Do not modify the Universal Master Prompt without approval.
- Do not introduce new dependencies for manual video production.
- Use product selection guidelines as advisory context only.

## 14. Future Direction

Video automation may be considered after the manual workflow has been validated across multiple product categories and sufficient production data has been collected.
