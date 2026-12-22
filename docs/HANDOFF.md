# HANDOFF — สถานะล่าสุดสำหรับ session ใหม่

> generated 2026-12-23T01:10+07:00 โดย `python3 scripts/pipeline.py handoff`
> session ใหม่: อ่านไฟล์นี้ก่อน แล้วค่อยอ่าน `rules/core.md` + ไฟล์ stage ที่จะทำ

## AUTO (จาก script)

### Git
- branch: `feat/ba-brief-v2`
- uncommitted:
```
 M data/ab_state.json
 M data/fb_insights.json
 M data/tune_pending.json
 M docs/HANDOFF.md
?? docs/poc/2026-12-27-flow-log.md
```
- unpushed: (none/unknown)
- recent commits:
```
acc290c feat: block live posts without QA and fresh stock, and image gen without approved words
f953587 fix: show missing click data as not available and report FB link clicks
a5f1961 docs: update session handoff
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
### 23 ธ.ค. ~06:45 แก้โค้ด 3 จุด (commit ในเครื่อง ยังไม่ push; STP สั่ง "ทั้งหมด")
- dashboard โชว์ "ไม่มีข้อมูล" แทน 0 คลิก (dashboard ยังไม่เคย deploy, .env ไม่มี DASH_URL)
- gen_images ต่อคำ callout จาก words-ok.json เข้า prompt ของรูปนั้น + สั่งห้ามเขียนตัวหนังสือ; dry-run บนสำเนา pack แล้ว ผลกับรูปจริงรอวัดที่ pack 27 ธ.ค.
- 21:00 ตั้งใหม่ไม่ได้; pack _2100 ที่อยู่บน FB แล้ว (23, 24 ธ.ค.) ยังผ่าน validate-queue; launchd mark-published รอบ 21:15 ยังไม่แตะ เอาออกได้หลัง 24 ธ.ค. ถ้า STP OK
- ข้อ "dashboard_sync ยังอาจนับเป็น 0" และข้อเสนอ 21:00 / callout ด้านล่างทำแล้ว

### 23 ธ.ค. ~01:10 สถิติคลิก + ด่านก่อน gen/โพสต์ (push แล้วถึง acc290c บน feat/ba-brief-v2)
- คลิกที่ไม่มีข้อมูลแสดง "ไม่มีข้อมูล" ไม่ใช่ 0; ต้อง export Click report ใหม่ (ใน click-reports/ มีถึง 9 ธ.ค.); รายงานดึงคลิกลิงก์ FB ได้
- ก่อน gen: `pipeline.py approve-words --package <pack> --line ... x4`; ก่อน --live: `pipeline.py approve-images <pack...>` + สต็อกไม่เกิน 24 ชม. (ของเก่าด้านล่างเรื่อง "ข้อเสนอรอ STP" 2 ข้อแรกกับ bug คลิกเป็น 0 ทำแล้ว)
- ยังไม่เคยใช้กับโพสต์จริง; dashboard_sync ยังอาจนับคลิกที่ไม่มีข้อมูลเป็น 0

### 23 ธ.ค. ~01:00 รอบหาสินค้าใหม่ (ธีม A ของรับปีใหม่)
- STP ไม่เอา 10 ตัวใน shortlist-27-pick/pick2 ("สินค้าไม่น่าซื้อ") งานค้างข้อ 1 ด้านล่างถูกแทนด้วยรอบนี้
- พร้อมแล้ว: `output/.handoff/theme-2026-12-23.js` (สร้างใหม่: `.venv/bin/python scripts/theme_snippet.py`); ทดสอบกับ fetch จำลองแล้ว ยังไม่เคยรันบนหน้าจริง; commit ในเครื่องแล้ว ยังไม่ push
- ตอน STP อยู่คอม (ทีละขั้นต่อข้อความ, เช็ค pbpaste ก่อน): paste ใน Console ของ affiliate.shopee.co.th (~2 นาที) > `theme_snippet.py --sheet <json>` > คัด 6-8 ตัวจากรูป (อยากได้ทันที, รูปสวย, ปัญหา>ผลลัพธ์ชัด) > `--sheet <json> --ids ...` > ส่งภาพให้ STP เลือก > coordinator เขียนคำ callout > STP OK ก่อน gen
- ลิงก์ Sub ID สร้างใน paste เดียวกัน (sub4 = FB20261227) ของตัวผ่านเกณฑ์สูงสุด 40 ตัว

### สถานะ 23 ธ.ค. ~00:20
- โพสต์ตั้งเวลาบน FB ถึง 26 ธ.ค. 19:30 (pack อยู่ output/scheduled/); ยังไม่มี pack 27 ธ.ค.
- แผนลด token `docs/plans/reduce-token-plan.md`: ข้อ 2 (วัด + ตัด HANDOFF) และข้อ 3 (`build-pack`) ทำแล้ว; กฎข้อ 1, 4, 5 อยู่ใน rules/; ยังไม่เคยรันกับ pack ใหม่จริง

### งานค้าง (ตามลำดับ)
1. 2 pack ของ 27 ธ.ค.: รอ STP เลือกเลขจาก output/.handoff/shortlist-2026-12-27-pick.png (1-6) และ -pick2.png (7-10); ข้อมูลใน .json ชื่อเดียวกัน, log เวลาใน docs/poc/2026-12-27-flow-log.md. ต่อด้วย: ส่งข้อมูลสินค้าให้ coordinator เขียนการ์ดเรื่อง > STP OK คำ > offer (ต้องทำที่คอม) > brief > build-pack. STP ไม่อยู่หน้าคอม
2. context วัดแล้ว (ไฟล์แผน "ผลวัดรอบ 2"); auto_gen จำกัด tool เหลือ Bash,Read,Edit,Write แล้ว (coordinator เลือก 23 ธ.ค.) คุณภาพยังไม่พิสูจน์จนกว่าจะรัน pack 27 ธ.ค.; กลับแบบเดิม `AUTO_GEN_FULL_TOOLS=1` ใน .env
   - เช็คตอนลอง: `pipeline.py rules <stage>` ยาวเกิน Bash output (38 KB โดนตัด) ต้องดูว่า headless อ่านครบ (เป็นมาก่อนแล้ว)
   - `schedule-batch --live` ยังไม่เคยยิงจริง รอบแรกเช็คใน Business Suite; push รอ STP
3. pre_qa flag รูป 26 ธ.ค. ที่ STP ผ่านแล้ว (room ใบ 3 ทั้ง 2 pack, near_duplicate มะละกอใบ 4): build-pack หยุดให้ดูรูป ไม่ gen เอง (coordinator เลือก 23 ธ.ค.); เกณฑ์ pre_qa ยังไม่ปรับ
4. เช็คตะกร้า 25 ธ.ค. 2 โพสต์ (มู่ลี่, เสื่อโยคะ) ยังไม่มีบันทึกว่าเช็ค; 23 ธ.ค. 12:00 และ 26 ธ.ค. STP เช็คแล้ว OK
5. pvc-blind 25 ธ.ค. validate-queue FAIL (reel-caption {LINK_V} ว่าง); rclone gdrive token หมดอายุ (`rclone config reconnect gdrive:`); folder Reels ยังไม่วาง
6. merge feat/ba-brief-v2 เข้า main รอ STP OK; bug สถิติคลิก FB เป็น 0; self_clicks ยังไม่ทำ; Reel มู่ลี่

### STP ตัดสินใจแล้ว / ข้อควรจำที่ยังไม่อยู่ใน rules/
- STP OK คำ 4 บรรทัดก่อนทำรูป; มีดขูดรูป 1 (ข้อความทับมะละกอ) ปล่อยตามเดิม
- แจ้งเตือนมือถือปิดอยู่ (เปิด = `NOTIFY_ENABLED=1` ใน .env); แบบใหม่ (วันละ 1 ข้อความ 08:00) ยังไม่อนุมัติ
- ข้อเสนอรอ STP: `fb_post --live` เช็ค QA+สต็อกซ้ำ, ห้าม gen ถ้ายังไม่ OK คำ, เอา 21:00 ออก, ใส่คำ callout เข้า prompt ภาพ
- test/script ใช้ `.venv/bin/python` (`python3` ของ brew ไม่มี numpy/pytest); ถาม STP ก่อน push ทุกครั้ง

### คำถามที่ยังรอ STP
- (ไม่มี)
<!-- MANUAL:END -->
