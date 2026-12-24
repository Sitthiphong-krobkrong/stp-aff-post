# HANDOFF — สถานะล่าสุดสำหรับ session ใหม่

> generated 2026-12-24T01:46+07:00 โดย `python3 scripts/pipeline.py handoff`
> session ใหม่: อ่านไฟล์นี้ก่อน แล้วค่อยอ่าน `rules/core.md` + ไฟล์ stage ที่จะทำ

## AUTO (จาก script)

### Git
- branch: `feat/ba-brief-v2`
- uncommitted:
```
 M docs/HANDOFF.md
```
- unpushed: (none/unknown)
- recent commits:
```
f9833e8 docs: update session handoff after swapping the PVC blind post
ac77ea4 docs: add the PVC blind set as an approved callout reference
dd16733 docs: update session handoff after rewording four scheduled posts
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
  [STP] shortlist 2026-12-25-pick รอเลือกเลข -> open output/.handoff/shortlist-2026-12-25-pick.png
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

### สถานะ Reels (24 ธ.ค. ~02:05) - อ่านอันนี้ก่อน
- caption ทั้ง 5 ตัวเปลี่ยนเป็นชุดใหม่ 2 บรรทัดที่ STP อนุมัติแล้ว (~01:51, อ่านกลับจาก Drive ตรง)
- Drive 2-ready/ มี 5 ตัว: 28 ธ.ค. ที่แขวนประตู, 29 กล่องแก้ว, 30 หมอนรองคอ, 2 ม.ค. พรมเช็ดเท้า, 3 ม.ค. ที่วางขวด
- ที่แขวนไม้กวาด (1 ม.ค.) ทิ้งแล้ว แทนด้วยที่เก็บไม้แขวน GEESO 44326195068 รอรูปรีวิวจริงจาก STP ก่อน gen
- ยังไม่โพสต์ FB; caption-reel.txt ยังไม่มีลิงก์ -V (28 ธ.ค. มีแล้ว); ไม่ commit
- โฟลเดอร์ 1-todo/2027-01-01-broom-holder ยังอยู่ใน Drive (ห้ามลบเอง)

### เปลี่ยนสินค้า (24 ธ.ค. ~02:00)
- STP ทิ้งที่แขวนไม้กวาด (ไม่ต้องทำต่อ, ไฟล์เก็บไว้); แทนด้วยที่เก็บไม้แขวน GEESO 44326195068 (shop 992764736); ยังไม่ gen ภาพ รอรูปรีวิวจริงจาก STP; ref: output/reels/hanger-stand/work/listing.jpg

### ไม้กวาด shot 2 C close-up (24 ธ.ค. ~01:55)
- broom-shot2-C.png (3 ด้าม) รอ STP; ถ้าผ่าน ต้องแก้ prompt-shot2 (ตอนนี้พูดถึง four tools) และอัป 1-todo แทน v4; ถ้าไม่ผ่าน coordinator จะเสนอสินค้าอื่น หยุด gen ตัวนี้

### ไม้กวาด shot 2 ถ่ายใหม่ทั้งใบ (24 ธ.ค. ~01:45)
- STP ไม่ผ่าน v6 (ลอย ไม่เนียน); ใช้ broom-shot2-A.png รอตรวจ; B เสีย 2 รอบ (ตะขอ 6 อัน, ด้ามม็อบงอ) อยู่ใน work/; อย่า patch ต่อจาก v4-v6

### ไม้กวาด shot 2 v6 (24 ธ.ค. ~01:35)
- ใช้ broom-shot2-v6.png (แทน v5) ทำตามรูปจริงที่ STP ส่ง (work/real-*.png ห้าม commit); Drive 1-todo ยังเป็น v4

### ไม้กวาด shot 2 v5 (24 ธ.ค. ~01:35)
- ใช้ output/reels/broom-holder/broom-shot2-v5.png (ที่แขวนตรงตาม listing); Drive 1-todo/2027-01-01-broom-holder/shot2.png ยังเป็น v4 รอ coordinator ดูก่อนอัป

### Reel ที่วางขวด 3 ม.ค. (24 ธ.ค. ~01:20)
- STP ผ่าน (ชุดที่มีผู้หญิงใน shot 2); ขึ้น Drive 2-ready/2027-01-03-bottle-rack/ ; ยังไม่มีลิงก์ -V; ยังไม่โพสต์

### Reel หมอนรองคอ 30 ธ.ค. (24 ธ.ค. ~00:55)
- STP ผ่าน; ต่อคลิปแล้ว ขึ้น Drive 2-ready/2026-12-30-neck-pillow/ ; ยังไม่มีลิงก์ -V ใน caption-reel.txt; ยังไม่โพสต์

### Reel กล่องแก้ว 29 ธ.ค. (24 ธ.ค. ~00:45)
- STP ผ่าน; ต่อคลิปแล้ว ขึ้น Drive 2-ready/2026-12-29-glass-box/ (1-todo ชุดเดิมยังอยู่); ยังไม่มีลิงก์ -V ใน caption-reel.txt; ยังไม่โพสต์

### Reels ขึ้น Drive แล้ว (24 ธ.ค. ~00:32)
- https://drive.google.com/drive/folders/1Nprb3WBinMLAz0kETONT9KlLEmOHU-q- : 2-ready/ 28 ธ.ค. (คลิป+caption), 1-todo/ 29 ธ.ค.-4 ม.ค. (รูป+prompt); 29 ไฟล์ rclone check ตรง
- ต้นทาง output/reels-drive/ (gitignored); copy เท่านั้น ไม่ sync/ลบ
- ถัดไป: STP gen คลิปจาก 1-todo; final.mp4 28 ธ.ค. ยังไม่มีใครดู/ฟังตัวที่ต่อใหม่
### ภาพ Reels พรมเช็ดเท้า + ผ้าขนหนู (24 ธ.ค. ~00:30) - เสร็จ รอ coordinator ตรวจ
- output/reels/door-mat/mat-shot1.png, mat-shot2.png (ชุดมุมมองตัวเองเก็บที่ work/mat-shot{1,2}-pov.png)
- output/reels/towel/towel-shot1.png, towel-shot2.png (สีเบจ)
- อ้างอิงรูป listing รูปเดียวต่อสินค้า ยังไม่มีรูปผู้ซื้อ ไม่รู้ขนาดพรมจริง
### ภาพ Reels ไม้กวาด + หมอนรองคอ (24 ธ.ค. ~00:10) - เสร็จ; หมอน coordinator อนุมัติแล้ว, ไม้กวาด v4 รอตรวจ
- ไม้กวาด: broom-shot1.png + broom-shot2-v4.png (เอาแขนออกแล้ว; STP ว่า v3 แขนยาว ไม่ใช้)
- หมอน: neck-pillow/pillow-shot1-v2.png (รอบ 2) + pillow-shot2-v2.png (รอบ 1); จุดอ่อน: shot1 หัวตกไม่ถึง 25-30 องศา ท้ายทอยยังพิง headrest
### ภาพตั้งต้น Reels 3 ตัว (23 ธ.ค. ~00:00) - ต้องทำต่อ: หมอนรองคอ
- ขวดน้ำ: output/reels/bottle-rack/bottle-shot1.png, bottle-shot2.png (coordinator อนุมัติแล้ว ไม่ต้องแตะ)
- ไม้กวาด: output/reels/broom-holder/broom-shot1.png ผ่านการตรวจเอง; broom-shot2.png = รอบ 1 (แขนปกติ แต่ด้ามยังไม่จ่อคลิป และคลิปเกิน 4) รอบ 2 อยู่ work/shot2-v2.png (คลิปถูก แต่แขนลอดหลังที่โกยผง ใช้ไม่ได้); ครบ 2 ครั้งแล้ว รอ coordinator ตัดสิน
- หมอนรองคอ: ชุดใน output/reels/neck-pillow/ ไม่ผ่าน ให้ทำใหม่ทั้ง 2 ภาพ (สูงสุดภาพละ 2 ครั้ง; ถ้าหมอนยังผิด หยุดแล้วบอก coordinator จะเปลี่ยนสินค้า)
  - มุม: จากที่นั่งฝั่งตรงข้ามทางเดิน เยื้องหลังนิดหน่อย ในรถทัวร์ เบาะพนักสูงมี headrest; หันหน้าเข้าหน้าต่างเล็กน้อย เห็นแค่หู ขอบแก้ม ท้ายทอย; ลำตัวบนกับ headrest อยู่ในเฟรมครบ
  - shot 1: หลับตาสัปหงก หัวตกไปทางหน้าต่าง 25-30 องศา ไม่มีอะไรรอง มือข้างหนึ่งแตะข้างคอ
  - shot 2: คน เบาะ เสื้อ หน้าต่างเดิม; หัวตรงพิง headrest หมอนรอบคอ ปีกข้างนูนแตะกราม ขนาดจริง มือวางบนตัก
  - หมอนเป็นทรง U ปีกข้างสูงกว่าด้านหลัง (ไม่ใช่วงแหวนแบน) เปิดด้านหน้า; ref: output/reels/neck-pillow/work/listing.jpg
  - คนเป็นผู้ใหญ่ ของใช้แล้วแต่สะอาด ไม่ชำรุด ภาพมือถือธรรมดา ไม่มีตัวหนังสือ/แบรนด์
- วิธี gen: `bash output/reels/gen.sh <dir> <name> <prompt.txt> [refs...]` (codex exec, ออก <dir>/<name>.png 1080x1920); side-by-side: `.venv/bin/python output/reels/sbs.py <dir> pillow`
- ราคา/สต็อกวันนี้ยังไม่เช็ค (หน้า Shopee บล็อกถ้าไม่ login), มีรูป listing ตัวละ 1 รูป ไม่บอกขนาด
- ไม่ gen คลิป ไม่แตะ Facebook ไม่ commit/push

### Reels ถึง 4 ม.ค. (23 ธ.ค. ~23:25)
- รอ STP เลือก 3 ตัวจาก output/reels/theme-pick-reels-2026-12-23.png (7 ตัว; thread แนะนำ 1,2,3 / coordinator แนะนำ 1,4,7 และจะถาม STP ใน project chat)
- พอ STP เลือก: เช็คราคา+สต็อกวันนี้ก่อน (ข้อมูลในใบมาจาก scrape 11-23 ธ.ค.) แล้วค่อยดึงลิงก์
- เลข: 1=43652961507 2=3272170418 3=24047772933 4=56006157540 5=44326195068 6=23445901970 7=22746484709
- กล่องแก้ว Reel: output/reels/glass-box-27/shot1-start.png (final), shot2-start.png (แก้แขนแล้ว) รอ coordinator ตรวจ; ยังไม่ gen คลิป

### Reel 28 ธ.ค. ย้ายไปใช้ที่แขวนหลังประตู (23 ธ.ค. ~21:50)
- คลิปไม้ปัดฝุ่นเพี้ยนทั้ง Flow และ Meta; coordinator ย้ายไปที่แขวนประตู (STP ยังไม่ได้ยืนยัน)
- ภาพ 9:16: output/reels/door-hook-28/{start,end,shot2}.png รอ STP approve ก่อน gen คลิป
- STP ไม่เอาภาพนิ่งตัดต่อกัน
- START ทำใหม่ ~21:36 (กระเป๋าอยู่บนกองผ้า ขนาดเท่า END); รอ STP ดู; ไฟล์ทำงาน/สคริปต์อยู่ output/reels/door-hook-28/work/
- คลิปที่แขวนประตูเสร็จแล้ว (Meta 2 คลิปต่อกัน 14.6 วิ); ลิงก์ Reel -V เก็บใน pack แล้ว https://s.shopee.co.th/6AnaeJf8lP (ตรวจปลายทางแล้ว)

### Reel ไม้ปัดฝุ่นขนแกะ 28 ธ.ค. (23 ธ.ค. ~19:55)
- ภาพ END 9:16 รอ STP เลือก: output/reels/duster-28/end-v3d.png (แนะนำ) หรือ end-v4d.png; ใบก่อนหน้าไม่ใช้
- STP: ด้ามต้องตรงแนวเดียวกับขน ด้ามไม้ไผ่สีอ่อน+ห่วงหนัง; ขนยาวฟูไม่เป็นระเบียบ
- ทำ START แล้ว: output/reels/duster-28/start.png จาก end-v3d (เลือกไปก่อนโดย coordinator, STP ยังไม่ได้ยืนยัน); ถัดไปรอ STP ดูคู่ START/END แล้วค่อย gen คลิป; แผน: plans/reels-trial-draft.md ในไฟล์โปรเจกต์
- มีคู่ปัดขวาไปซ้ายด้วย: start-rl.png / end-rl.png (โต๊ะ END เงากว่าใบอื่น); รอ STP เลือกคู่ (คู่ซ้ายไปขวา = start.png / end-v3d.png)
- ใช้คู่ขวาไปซ้าย (coordinator): START = start-rl4.png, END = end-rl4.png; คู่อื่นเก็บไว้เฉยๆ
- รูปรีวิวผู้ซื้อใช้อ้างอิงเท่านั้น ห้าม commit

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
