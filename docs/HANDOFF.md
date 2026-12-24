# HANDOFF — สถานะล่าสุดสำหรับ session ใหม่

> generated 2026-12-23T16:06+07:00 โดย `python3 scripts/pipeline.py handoff`
> session ใหม่: อ่านไฟล์นี้ก่อน แล้วค่อยอ่าน `rules/core.md` + ไฟล์ stage ที่จะทำ

## AUTO (จาก script)

### Git
- branch: `feat/ba-brief-v2`
- uncommitted:
```
 M docs/HANDOFF.md
```
- unpushed:
```
24e3814 docs: add Facebook and Shopee analysis and the 27 Dec flow log
cfc4789 chore: update post data and save the approved product pool
a49d53c docs: record the four-line callout standard and the realistic photo method
007d48d feat: add bedroom door and fridge shelf room scenes
5752719 feat: allow a per-item override of the image generation risk screen
... (+1 lines, run the command for full output)
```
- recent commits:
```
24e3814 docs: add Facebook and Shopee analysis and the 27 Dec flow log
cfc4789 chore: update post data and save the approved product pool
a49d53c docs: record the four-line callout standard and the realistic photo method
```

### Pipeline status
```
=== Pack Plan (ใครต้องลงมือ + คำสั่ง) ===
  batch: sub_id_link=8, ref_512=7 (รวม 15 pack)
  [STP] shortlist 2026-12-15 รอเลือกเลข -> python3 scripts/candidate_grid.py output/.handoff/shortlist-2026-12-15.json
  [STP] shortlist 2026-12-19 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-19.png
  [STP] shortlist 2026-12-21 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-21.png
  [STP] shortlist 2026-12-22 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-22.png
  [STP] shortlist 2026-12-25-pick รอเลือกเลข -> open output/.handoff/shortlist-2026-12-25-pick.png
  [STP] shortlist 2026-12-27-pick รอเลือกเลข -> open output/.handoff/shortlist-2026-12-27-pick.png
... (+104 lines, run the command for full output)
```

> queue/run-log: รัน `pipeline.py queue` / `pipeline.py run-log` เอง (ไม่ใส่ที่นี่เพื่อลด token)

## MANUAL (Claude session ที่ปิดงานเป็นคนกรอก)

<!-- MANUAL:START -->
### อัปเดต 24 ธ.ค. (merge เข้า feat/ba-brief-v2 แล้ว: STP เลือก "merge ทั้งหมด" 24 ธ.ค. 15:52; main ยังไม่แตะ)
- Reels folder (จาก claude/project-thread-fprr4y) merge แล้ว: โฟลเดอร์ Drive แบบ 1-todo / 2-ready / _done, `flow/` + `meta/`, watcher 15 นาที (`drive_sync --watch`). ยังต้องรัน `install_launchd.sh` + `drive-sync --migrate` (ดูรายการก่อน `--apply`) บน Mac
- ตัดต่อ Reel `scripts/reel_edit.py` (branch feat/reel-edit): ต่อช็อต + ตัดหัวท้ายรอบเสียงพูดอัตโนมัติ + ปรับเสียง (loudnorm 2 รอบ -15 LUFS) + โลโก้ฟ้ามุมซ้ายบน 110 px (45% ปกติ, 60% ถ้ามุมรก วัดเอง) ; `reel_final.py` ใช้ตัวนี้ให้ final.mp4 อัตโนมัติ. โฟลเดอร์ที่มีไฟล์ shot1, shot2... ต่อทุกช็อต (ตัวใหม่สุดต่อเลข), ไม่งั้นใช้คลิปล่าสุดตัวเดียวเหมือนเดิม. ทับค่าได้ด้วย `edit.txt` ในโฟลเดอร์ (`shot1.mp4 0.9:7.4`, `opacity 0.60`). `--music` มีแต่ปิดไว้ (เพลง CC0 ยังไม่เลือก; STP ใส่เพลงเองในแอป FB). เทียบกับตัวทำมือ: ท้ายช็อตสุดท้ายยาวกว่า 1-3 วิ
- ตั้งเวลา Reel `scripts/schedule_reels.py` (claude/project-thread-8skaj5): ตั้ง Reel พร้อมป้าย AI; ลอง dry-run ผ่าน 5 คลิป ยังไม่เคยยิงจริง ไม่รู้ว่าตะกร้า Shopee ขึ้นเองไหม
- `auto_gen.py` จำกัดเครื่องมือ (fix/auto-gen-tool-limits) ปิดช่องโหว่ให้ `claude -p` อ่าน token ไม่ได้
- ผลตรวจเสียง Reel ที่ทำมือ: ตะขอประตูมีเสียงหาย 3.45-4.0 วิ (ต้นเหตุจากคลิป Meta); แก้เติม room tone แล้ว รอ STP ดู ยังไม่แทนที่ใน Drive

### สถานะ 23 ธ.ค. ~16:15
- คิว FB 26-27 ธ.ค. 4 โพสต์ อ่านกลับตรง (เวลา, รูป 4, caption, ลิงก์), pack อยู่ output/scheduled/ (id ขึ้นต้น 1396554406882557)
  - 26/12 12:00 ถุงสุญญากาศ ..._122111814165572380
  - 26/12 19:30 มีดขูดมะละกอ ..._122111814909572380
  - 27/12 12:00 ที่แขวนประตู ..._122111812629572380
  - 27/12 19:30 กล่องแก้ว ..._122111813607572380
- ถุง/มะละกอ/กล่องแก้ว สลับเป็นคำ+caption ใหม่แล้ว โพสต์เก่าลบแล้ว (ชุดเก่า: output/archive-replaced/; สต็อกถุง+มะละกอ STP เช็คเอง)
- ยังไม่มี pack 28 ธ.ค. เป็นต้นไป; pool ที่ STP ชอบ: data/approved_pool_2026-12-23.json

### NEXT (STP 23 ธ.ค.)
- ทำแล้ว 23 ธ.ค. ~17:00: สลับคำ+caption 4 โพสต์ (STP ยืนยันในเธรด+สต็อกครบ; อ่านกลับตรง; โพสต์เก่าลบแล้ว) id ขึ้นต้น 1396554406882557
  - 23/12 19:30 slide box ..._122111829375572380
  - 24/12 12:00 ตะกร้าผ้า ..._122111829705572380
  - 24/12 19:30 ก้านไม้หอม ..._122111830035572380
  - 25/12 19:30 เสื่อโยคะ ..._122111830743572380
  - 25/12 12:00 มู่ลี่ PVC ..._122111856621572380 (สลับ 18:46 หลัง STP ยืนยัน; อ่านกลับตรง; โพสต์เก่าลบแล้ว)
  - คิวรวม 9 โพสต์ (23-27 ธ.ค.) ไม่ซ้ำ; STP เช็คตะกร้า+ป้าย AI 5 โพสต์นี้ด้วย
- NEXT 2: Reels: merge เข้า feat/ba-brief-v2 แล้ว (24 ธ.ค.) > login Google Drive > ติดตั้ง launchd บน Mac
- STP เช็ค: ตะกร้า Shopee + ป้าย AI ของ 4 โพสต์ 26-27 ธ.ค.

### งานค้าง
1. STP เช็คตะกร้า Shopee + ป้าย AI ในแอปมือถือ ทั้ง 4 โพสต์ของ 26-27 ธ.ค. (ป้าย AI: API รับแล้ว อ่านกลับไม่ได้)
2. เช็คตะกร้า 25 ธ.ค. 2 โพสต์ (มู่ลี่, เสื่อโยคะ) ยังไม่มีบันทึก
3. pvc-blind 25 ธ.ค. validate-queue FAIL (reel-caption {LINK_V} ว่าง); rclone gdrive token หมดอายุ (`rclone config reconnect gdrive:`); folder Reels ยังไม่วาง; Reel มู่ลี่
4. pre_qa flag รูป 26 ธ.ค. ที่ STP ผ่านแล้ว (room ใบ 3, near_duplicate มะละกอใบ 4); เกณฑ์ยังไม่ปรับ
5. แผนลด token `docs/plans/reduce-token-plan.md`: auto_gen จำกัด tool แล้ว คุณภาพยังไม่พิสูจน์ (กลับแบบเดิม `AUTO_GEN_FULL_TOOLS=1`); `pipeline.py rules <stage>` ยาวเกิน Bash output ต้องดูว่า headless อ่านครบ
6. merge feat/ba-brief-v2 เข้า main รอ STP OK; self_clicks ยังไม่ทำ

### STP ตัดสินใจแล้ว / ข้อควรจำที่ยังไม่อยู่ใน rules/
- OK คำ 4 บรรทัดก่อนทำรูป; รอบปรับคำ 23 ธ.ค. เปลี่ยนแค่ text/caption ไม่ปรับรูป
- ความยาวเกิน 28 ยกเว้นเฉพาะใบ: ที่แขวนใบ 1 (30), มีดขูดใบ 1 (29, coordinator ให้ผ่าน)
- แจ้งเตือนมือถือปิดอยู่ (เปิด = `NOTIFY_ENABLED=1` ใน .env); แบบใหม่ (วันละ 1 ข้อความ 08:00) ยังไม่อนุมัติ
- test/script ใช้ `.venv/bin/python`; ถาม STP ก่อน push ทุกครั้ง
- repo เป็น public: ห้าม commit .env, token, รูปรีวิวผู้ซื้อ, screenshot ของ STP
<!-- MANUAL:END -->
