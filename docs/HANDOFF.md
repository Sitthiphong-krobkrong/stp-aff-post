# HANDOFF — สถานะล่าสุดสำหรับ session ใหม่

> generated 2026-12-25T09:41+07:00 โดย `python3 scripts/pipeline.py handoff`
> session ใหม่: อ่านไฟล์นี้ก่อน แล้วค่อยอ่าน `rules/core.md` + ไฟล์ stage ที่จะทำ

## AUTO (จาก script)

### Git
- branch: `feat/ba-brief-v2`
- uncommitted:
```
 M data/fb_insights.json
 M docs/HANDOFF.md
```
- unpushed: (none/unknown)
- recent commits:
```
4a06d69 chore: update Facebook insights data for 24 Dec
e1550ad docs: handoff update after branch merges and Reels status
6c94045 docs: update handoff for reel editing, reel scheduling and auto-gen limits merges
```

### Pipeline status
```
=== Pack Plan (ใครต้องลงมือ + คำสั่ง) ===
  batch: sub_id_link=8, ref_512=7 (รวม 15 pack)
  [STP] shortlist 2026-12-15 รอเลือกเลข -> python3 scripts/candidate_grid.py output/.handoff/shortlist-2026-12-15.json
  [STP] shortlist 2026-12-19 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-19.png
  [STP] shortlist 2026-12-21 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-21.png
  [STP] shortlist 2026-12-22 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-22.png
  [STP] shortlist 2026-12-23 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-23.png
  [STP] shortlist 2026-12-24 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-24.png
... (+103 lines, run the command for full output)
```

> queue/run-log: รัน `pipeline.py queue` / `pipeline.py run-log` เอง (ไม่ใส่ที่นี่เพื่อลด token)

## MANUAL (Claude session ที่ปิดงานเป็นคนกรอก)

<!-- MANUAL:START -->
### ชุดแก้ code A/B/C (25 ธ.ค.)
- A: merge เข้า `feat/ba-brief-v2` แล้ว + ติดตั้ง `reel-final` (python ใน `.venv`)
- B: FB token อยู่ใน Keychain (`stp-picks-fb` / `FB_PAGE_TOKEN`) เอาออกจาก `.env` แล้ว
- ตั้ง Reel ใหม่ด้วยมือ = เพิ่ม `item_id` + วันโพสต์ใน `data/reels.json` ไม่งั้นคลิก -V ไม่ถูกนับ
- C: ยังไม่เริ่ม แยก `status()` ใน `scripts/pipeline.py` + เก็บ ruff (ยังไม่ได้ติดตั้ง ruff) ห้ามเปลี่ยน behaviour/output; branch แยกจาก `feat/ba-brief-v2`, commit แยก; ทำใน thread ใหม่
- ถาม STP ก่อน push/merge ทุกครั้ง

### สถานะ (อัปเดต 25 ธ.ค.)
- PR #3 merge `feat/ba-brief-v2` เข้า `main` แล้ว (21ce8db); บน Mac ทำงานต่อบน `feat/ba-brief-v2`
- Flow ใหม่: Reel วันละ 1 ตัว 12:00, trial 28 ธ.ค. - 10 ม.ค.
  ```
  STP gen 2 shot (Meta AI) -> ต่อคลิป + โลโก้ (ไม่มีตัวหนังสือบนจอ)
  -> STP ตั้งเวลาเองใน FB (ใส่เพลง + ป้าย AI) -> โพสต์คลิปเดิมแบบไม่มีเพลงเป็น Shopee Video
  ```
- Drive Reels: https://drive.google.com/drive/folders/1Nprb3WBinMLAz0kETONT9KlLEmOHU-q- (rclone `gdrive:` ใช้ได้)

### Reels พร้อมแล้ว (Drive 2-ready/: final.mp4 + caption-reel.txt มีลิงก์ + caption-shopee-video.txt)
- 28/12 หมอนรองคอ, 29/12 ที่แขวนประตู, 30/12 กล่องแก้ว, 31/12 ที่วางขวด, 1/1 พรมเช็ดเท้า
- STP แจ้งว่าตั้งเวลาใน FB ครบ 5 ตัวแล้ว (ยังไม่ได้อ่านกลับตรวจ)

### คลิปถัดไป
- 2/1 ผ้าขนหนู (1-todo/2027-01-04-towels, ภาพตั้งต้น 2 shot) และ 3/1 ไม้ปัดฝุ่นขนแกะ (1-todo/2026-12-31-wool-duster, ใน Drive มี shot1) รอคลิปจาก Meta; ชื่อโฟลเดอร์เป็นวันเดิม
- 4/1 ที่เก็บไม้แขวน GEESO 44326195068: รอรูปรีวิวผู้ซื้อจาก STP ก่อน gen
- 5-10/1 ยังไม่เลือกสินค้า; ที่แขวนไม้กวาดทิ้งแล้ว (โฟลเดอร์ใน 1-todo ห้ามลบเอง)

### โพสต์รูป (ตั้งเวลาถึง 27/12 19:30 หลังจากนั้นไม่มี)
- ยังไม่มีบันทึกว่าเช็คตะกร้า Shopee + ป้าย AI (ดูในแอปมือถือ; ป้าย AI อ่านกลับผ่าน API ไม่ได้)
  - 25/12: 12:00 มู่ลี่ PVC, 19:30 เสื่อโยคะ
  - 26/12: 12:00 ถุงสุญญากาศ, 19:30 มีดขูดมะละกอ
  - 27/12: 12:00 ที่แขวนประตู, 19:30 กล่องแก้ว
- shortlist เก่า 15-25 ธ.ค. ที่ status บอกว่ารอเลือก เป็นของ flow เดิม ไม่ต้องเลือก

### Automation บน Mac
- พักอยู่ (ไม่ได้ load): `daily-shortlist`, `auto-prepare`, `dashboard-sync`
- `reel-final` ติดตั้งแล้ว; รัน `install_launchd.sh` แบบไม่ระบุชื่อ job จะ load job ที่พักไว้ด้วย
- `com.stp.shopee-clip` exit status ล่าสุด = 2 (ยังไม่ได้ดูสาเหตุ)
- `scripts/schedule_reels.py` เคยแค่ dry-run ยังไม่เคยยิงจริง ไม่รู้ว่าตะกร้า Shopee ขึ้นเองไหม

### งานค้าง
1. เช็คตะกร้า + ป้าย AI ของโพสต์รูป 6 ตัวข้างบน
2. แก้ code: ชุด A, B เสร็จแล้ว เหลือ C (ดูหัวข้อบนสุด)
3. `pre_qa` flag รูปที่ STP ผ่านแล้ว เกณฑ์ยังไม่ปรับ
4. แผนลด token (`docs/plans/reduce-token-plan.md`) พักไว้; ทำบางส่วน ยังไม่พิสูจน์ผล (`AUTO_GEN_FULL_TOOLS=1` = แบบเดิม)
5. แจ้งเตือนมือถือปิดอยู่ (เปิด = `NOTIFY_ENABLED=1` ใน .env); แบบวันละ 1 ข้อความ 08:00 ยังไม่อนุมัติ
6. Reel มู่ลี่ PVC พักอยู่; self_clicks ยังไม่ทำ

### ข้อควรจำ / STP ตัดสินใจแล้ว (ยังไม่อยู่ใน rules/)
- ก่อนแทนที่ไฟล์สินค้า (คลิป รูป caption): copy ไฟล์เดิมเข้า `archive/` ของโฟลเดอร์สินค้า ใส่วันที่ในชื่อ เช็คว่าครบแล้วค่อยแทนที่ (Mac + Drive)
- Shopee Video caption: ไม่เกิน 150 ตัวอักษรรวม hashtag; 2 บรรทัด + tag สินค้า, tag หมวด, #STPPicks; ข้อความคนละชุดกับ caption-reel.txt
- โพสต์รูป: STP OK คำ 4 บรรทัดก่อนทำรูป
- test/script ใช้ `.venv/bin/python`; ถาม STP ก่อน push ทุกครั้ง
- repo เป็น public: ห้าม commit .env, token, รูปรีวิวผู้ซื้อ, screenshot ของ STP
<!-- MANUAL:END -->
