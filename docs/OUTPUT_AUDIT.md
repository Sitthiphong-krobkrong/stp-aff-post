# Output audit (2026-12-12) -- read-only, ยังไม่ได้ย้ายอะไร

ที่มา: ไล่ `output/**/product.json` เทียบ item_id กับ published/ scheduled/ ready-to-post/

## 1. output/research/01-scrapes/prepare-* (17 pack)

| กลุ่ม | จำนวน | pack | ควรทำ |
|---|---|---|---|
| สำเนาซ้ำของ pack ที่ published แล้ว | 6 | prepare-12-08: t-shirt เชิ้ตจีน, วาสลีน, magnetic wallet; prepare-12-09: pupa เชิ้ตจีน, goojodoq พัดลม, oscrop สายชาร์จ | archive (ของจริงอยู่ output/published/) |
| สำเนาซ้ำของ pack ที่ scheduled แล้ว | 5 | prepare-12-15 twostar bomber; prepare-12-17 spin-mop sj, wall-shelf; prepare-12-18 solar-light, curtain-rod | archive (ของจริงอยู่ output/scheduled/) |
| drop แล้ว ไม่มีรูป | 3 | prepare-12-13 seagull silicone (link ว่าง ทำให้ snippet --week พัง); prepare-12-15 น้ำพริกไข่มันกุ้ง, monchhichi wallet | archive/dropped |
| drop แล้ว มีรูป gen ไว้ | 2 | prepare-12-17 เครื่องมือตาไก่ (eyelet); prepare-12-18 SWEET HOME (bedsheet) | archive/dropped (เก็บรูปไว้ ห้ามลบ) |
| POC | 1 | prepare-12-19 ที่ตั้งโชว์รองเท้า | คงไว้ |

ผลข้างเคียง: `pipeline.py status` Pack Plan และ `offer_snippet.py --week` นับสำเนา/pack drop เหล่านี้เป็นงานค้าง ทำให้ STP ดูเหมือนมี ~16 pack ต้องวางลิงก์ จริงๆ ไม่เกิน 1 (POC)

## 2. โฟลเดอร์อื่น

| ที่ | ขนาด | สถานะ | ควรทำ |
|---|---|---|---|
| research/00-archive | 543 MB, 61 pack (22 published, 9 scheduled, 30 ไม่ live) | archive อยู่แล้ว | คงไว้ (ค่อย prune ภายหลัง) |
| research/03-qa-pending | 40 MB, 2 pack (เป็น scheduled แล้ว) | stale | archive |
| research/image-tests | 10 pack ทดลอง | ทดสอบเก่า | archive |
| research/02-candidates | 3 | candidate ไม่ใช้ | archive/dropped |
| research/spare | 42 MB, 2 | สำรองไม่ได้ใช้ | archive/dropped |

## 3. ข้อเสนอ (ยังไม่ทำ รอ STP OK)
- เพิ่มคำสั่ง `pipeline.py archive-pack <dir> --reason dropped|duplicate` ย้ายไป `output/archive/<reason>/<date>-<name>` (ไม่ลบ) + บันทึก `output/archive/index.json`
- ให้ `packs_needing_refresh`, `queue`, `status` ข้าม pack ที่ item_id อยู่ใน published/scheduled และข้ามเมื่ออยู่ใน archive
- ก่อนย้าย ตรวจว่า item_id ไม่ได้อ้างโดย published_index.json (dedup) ย้ายเฉพาะโฟลเดอร์ pack ไม่แตะ index

## 4. ทำแล้ว (2026-12-12, STP สั่ง)
- เพิ่ม `pipeline.py archive-pack` (scripts/archive_pack.py; default dry-run, `--apply` ย้ายจริง, ไม่ลบ, บันทึก `output/archive/index.json`)
- ย้ายแล้ว: duplicate 11, dropped 5 (prepare-*), stale 2 (03-qa-pending), dropped 2 (spare) ไป `output/archive/<reason>/`
- status / offer_snippet ข้ามสำเนาซ้ำของ pack published/scheduled อัตโนมัติ (pack ใหม่ที่ซ้ำก็ไม่ถูกนับ)
- ยังไม่ย้าย: research/image-tests, research/02-candidates, research/00-archive (ไม่ใช่โครงสร้าง pack)
