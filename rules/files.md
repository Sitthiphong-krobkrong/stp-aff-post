# File structure (อ่านเมื่อต้องหาที่เก็บไฟล์/โครง package)

```
output/
├── published_index.json          ← dedup index (lifecycle อัปเดตให้)
├── .handoff/handoff-<date>.json  ← output ของ prepare; queue อ่านจากที่นี่
├── research/
│   ├── 00-archive/               ← candidate ซ้ำ/ใช้ไม่ได้/archive แล้ว
│   ├── 01-scrapes/               ← raw scrape data + prepare-<date>/<item-id>-<slug>/ (package ที่ prepare สร้าง)
│   ├── 02-candidates/
│   │   └── YYYY-MM-dd/           ← วันโพสต์เป้าหมาย (Asia/Bangkok)
│   │       └── <item-id>-<product>/
│   ├── 03-qa-pending/            ← รอ QA ภาพ/variant; ยังไม่ส่ง STP
│   ├── image-tests/              ← งานทดลองภาพ
│   └── spare/                    ← niche/ราคาเกิน เก็บไว้ถ้ามีโอกาส
├── ready-to-post/
│   ├── pending-slot/<item-id>-<product>/  ← ผ่าน QA แต่รอรอบ
│   └── YYYY-MM-dd_HHmm-<product>/        ← กำหนดรอบแล้ว รอ STP ตั้งเวลา
├── scheduled/                    ← STP ตั้งเวลาแล้ว รอโพสต์จริง
├── published/<date>-<product>/
└── logs/                         ← log ของ launchd jobs

<package>/
├── product.json
├── post.json
├── brief.json                    ← AI เติม (creative เท่านั้น)
├── image-generation.md           ← render จาก brief.json
├── caption.txt
├── original/                     ← ref images (ห้ามโพสต์) + ref-512.webp
├── generated/                    ← clean images (ไม่มี text)
└── annotated/                    ← images + callout (ใช้โพสต์ Facebook)
```
