# Caption

caption ต่อ pack มี 3 ไฟล์ ใช้ hook เดียวกัน (hook ล็อกตอน brief = `brief.json hook`, ดู `rules/hook-callout-guide.md`)
เขียนหลังรูปผ่าน QA และ STP เลือกชุด callout แล้ว

| ไฟล์ | ช่องทาง | ลิงก์ | ตรวจด้วย |
|---|---|---|---|
| `caption.txt` | FB โพสต์รูป | affiliate_link (Sub ID ของโพสต์รูป) | `pipeline.py lint-caption --package <dir> --sync` |
| `reel-caption.txt` | FB Reel | `video_affiliate_link` (-V); ยังไม่มี = เว้น `{LINK_V}` | `python3 scripts/reel_caption.py lint <pack>` |
| `shopee-caption.txt` | Shopee Video | URL สินค้าเปล่า ไม่มี Sub ID | เหมือน reel (lint ตัวเดียวกัน) |

- เปิดดู `original/ref-512.webp` จริงก่อนเสมอ ห้ามอิงจากชื่อหรือ search result
- เขียนตาม `.claude/skills/stp-affiliate-caption/SKILL.md` (เนื้อหา, tone, rubric score >= 8.0 ถึง READY)
- format ไม่ต้องตรวจเอง: lint ตรวจ CTA บรรทัดสุดท้าย `พิกัดสินค้า: <URL>`, hashtag (3-6 ตัว มี #STPPicks #ShopeeAffiliate บรรทัดเดียวก่อน CTA),
  banned phrase (รวม ร้านระบุ/ร้านบอก/ร้านว่า), ราคาเป๊ะ, emoji, bullet, style label, สั่งให้ดูรูป, บรรทัดแรก = hook ใน brief.json
  ค่าทั้งหมดอยู่ที่ `scripts/caption_lint.py` และ `scripts/reel_caption.py`; `--sync` แก้บรรทัดพิกัดให้ตรง link ล่าสุดและเขียนเข้า `post.json`
- โครง FB: hook > เนื้อหา > hashtag > พิกัด; ไม่บังคับสูตร "เลยลอง...ตัวนี้" หรือ "...เดิม...แต่..." (ใช้ได้ถ้าเข้ากับเรื่อง); ความยาวเนื้อหา 265-315 ตัว = เตือนเท่านั้น
- hook: อ่าน `rules/caption-hooks.md`
- สร้างร่าง reel/shopee จาก caption.txt: `python3 scripts/reel_caption.py build <pack> [--write]`
- แก้เฉพาะ error ที่ lint แจ้ง ไม่ต้องเขียนใหม่ทั้งหมด
- Sub ID field 5 ของลิงก์ที่มีอยู่แล้ว (A/B) ปล่อยไว้ตามเดิม ห้ามสร้างใหม่; -V = ช่อง Reel
- เวลาโพสต์: 12:00 / 19:30 (วันละ 2 โพสต์รูป) + Reel 20:30
