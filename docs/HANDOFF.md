# HANDOFF — สถานะล่าสุดสำหรับ session ใหม่

> generated 2026-12-23T00:13+07:00 โดย `python3 scripts/pipeline.py handoff`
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
 M rules/qa-package.md
 M scripts/build_pack.py
 M tests/test_build_pack.py
```
- unpushed:
```
5680836 docs: trim handoff, add token plan rules and context measurement
6e4b9ed chore: keep handoff short and warn above 8 KB
c75d11f feat: add build-pack command from brief to preview sheet
```
- recent commits:
```
5680836 docs: trim handoff, add token plan rules and context measurement
6e4b9ed chore: keep handoff short and warn above 8 KB
c75d11f feat: add build-pack command from brief to preview sheet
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
  [STP] shortlist 2026-12-27 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-27.png
... (+102 lines, run the command for full output)
```

> queue/run-log: รัน `pipeline.py queue` / `pipeline.py run-log` เอง (ไม่ใส่ที่นี่เพื่อลด token)

## MANUAL (Claude session ที่ปิดงานเป็นคนกรอก)

<!-- MANUAL:START -->
### สถานะ 23 ธ.ค. ~00:20
- โพสต์ตั้งเวลาบน FB ถึง 26 ธ.ค. 19:30 (pack อยู่ output/scheduled/); ยังไม่มี pack 27 ธ.ค.
- แผนลด token `docs/plans/reduce-token-plan.md`: ข้อ 2 (วัด + ตัด HANDOFF) และข้อ 3 (`build-pack`) ทำแล้ว; กฎข้อ 1, 4, 5 อยู่ใน rules/; ยังไม่เคยรันกับ pack ใหม่จริง

### งานค้าง (ตามลำดับ)
1. 2 pack ของ 27 ธ.ค. (รอ STP เลือกสินค้า: output/.handoff/shortlist-2026-12-27.png) ใช้ flow ใหม่ แล้ววัดเทียบตารางเป้า (15 นาที)
2. context วัดแล้ว (ไฟล์แผน "ผลวัดรอบ 2"); รอ STP: ใส่ `--tools` ใน auto_gen (~46k > ~12k); `schedule-batch --live` ยังไม่เคยยิงจริง รอบแรกให้ดูผลใน Business Suite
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
