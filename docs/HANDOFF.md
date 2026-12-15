# HANDOFF — สถานะล่าสุดสำหรับ session ใหม่

> generated 2026-12-15T09:28+07:00 โดย `python3 scripts/pipeline.py handoff`
> session ใหม่: อ่านไฟล์นี้ก่อน แล้วค่อยอ่าน `rules/core.md` + ไฟล์ stage ที่จะทำ

## AUTO (จาก script)

### Git
- branch: `main`
- uncommitted: (clean)
- unpushed: (none/unknown)
- recent commits:
```
e4aa1a2 docs: trim HANDOFF and archive history; slim handoff generator
e3fc031 docs: update handoff for 19-20 Dec packs
46185e6 chore(data): update ab_state, fb_insights and tune_pending
```

### Pipeline status
```
=== Pack Plan (ใครต้องลงมือ + คำสั่ง) ===
  batch: caption=1 (รวม 1 pack)
  [AI] 23518919682-โฟมแท่งปักดอกไม้-โฟมทำช่อดอกไม้-แท่งโฟม-: เขียน caption
      $ python3 scripts/pipeline.py lint-caption --package output/research/01-scrapes/prepare-2026-12-19/23518919682-โฟมแท่งปักดอกไม้-โฟมทำช่อดอกไม้-แท่งโฟม- --sync

=== Handoff Files ===
  handoff-17dec-mop.json: 2 products, status=research_pending_manual_verification
  handoff-17dec-new.json: 2 products, status=research_pending_manual_verification
  handoff-17dec-shelf.json: 2 products, status=research_pending_manual_verification
  handoff-2026-12-04.json: 3 products, status=ready_3_of_3
  handoff-2026-12-06.json: 3 products, status=ready_3_of_3
  handoff-2026-12-07.json: 3 products, status=qa-pending-offer-variant
  handoff-2026-12-08.json: 3 products, status=research_pending_manual_verification
  handoff-2026-12-09.json: 3 products, status=published_3_of_3_user_reported
  handoff-2026-12-12.json: 2 products, status=scheduled_2_of_2_user_reported
  handoff-2026-12-13.json: 1 products, status=research_pending_manual_verification
  handoff-2026-12-14.json: 3 products, status=candidates_link_verified
  handoff-2026-12-15.json: 2 products, status=research_pending_manual_verification
  handoff-2026-12-16.json: 2 products, status=research_pending_manual_verification
  handoff-2026-12-17.json: 2 products, status=research_pending_manual_verification
  handoff-2026-12-18.json: 2 products, status=research_pending_manual_verification
  handoff-2026-12-19.json: 2 products, status=research_pending_manual_verification
  handoff-2026-12-20.json: 2 products, status=research_pending_manual_verification
  handoff-xf36-context.json: 2 products, status=research_pending_manual_verification

... (+47 lines, run the command for full output)
```

> queue/run-log: รัน `pipeline.py queue` / `pipeline.py run-log` เอง (ไม่ใส่ที่นี่เพื่อลด token)

## MANUAL (Claude session ที่ปิดงานเป็นคนกรอก)

<!-- MANUAL:START -->
### สถานะ (15 ธ.ค.)
- ตั้งเวลาบน FB แล้วถึง 20 ธ.ค.: 19 ธ.ค. 12:00 ไฟม่านดาว (Reels pick, -V) / 21:00 กระเป๋าเครื่องสำอาง; 20 ธ.ค. 12:00 ขวดน้ำ 4L (B, -V) / 21:00 MOMOVIDA ของเล่นหมา (A)
- Pack ที่ตั้งเวลาแล้วอยู่ `output/scheduled/`; รูป text-free sync ขึ้น Drive `stp-picks-flow` (Reels เสร็จแล้วย้ายไป `_done/`)
- Spare: cat plush, pet harness, plant stake
- Reels: XF36 15 ธ.ค., roller-blind 16, wall-shelf 17 (-V ทั้งหมด); STP ลองเพิ่มเพลง FB เองใน Business Suite
- ไฟโซล่า 18 ธ.ค. 21:00 สต็อก ~150 เช็คสดก่อนโพสต์ (ต้องผ่าน session Shopee)
- pack dust-mite-spray 13 ธ.ค. product_type sofa ซ้ำ ปล่อยไปตามเดิม

### วิธีเดินต่อ
- เติมคิว: `pipeline.py status` -> batch-prep (skill) -> link snippet `offer_snippet.py --links-only ...` -> STP วางใน Console -> `offer_apply.py` -> gen -> QA -> review_sheet -> STP approve -> `fb_post.py` ตั้งเวลา
- offer API เรียกตรงด้วย requests โดน 403 (anti-bot) ต้องผ่าน snippet ใน browser เท่านั้น
- test ต้องใช้ venv + pytest (ดู README); `python3 -m unittest` ล้มเพราะไม่มี pytest ไม่ใช่บั๊ก
- `prepare --items` สลับ slot เอง + ทิ้ง product_type ว่าง -> เช็ค/แก้มือใน handoff + product.json
- room-check scene 4 รูปให้ตรงกันทุก pack (plate v3 approve แล้ว)

### กฎ STP ที่ยังใช้ (ย่อ; ฉบับเต็มอยู่ใน rules/ และ memory)
- IMAGE: 4 รูปใน pack ใช้ scene เดียวกัน, สัดส่วนสินค้าตรง listing, ไม่มีโลโก้แบรนด์จริง
- QA: ภาพไม่สมมาตร/รก/callout ชิดหรือทับสินค้า ต้อง fail+gen ใหม่ก่อนถึง STP
- BLOCKLIST: ห้ามเลือกชั้นวางรองเท้า/ของที่ต้องจัดเรียงหลายชิ้น; เฉพาะของใช้ในบ้านทั่วไป (everyday filter)
- callout แบบลูกศรเป็นค่าเริ่มต้น; ลูกศร/ข้อความไม่ชิดขอบ
- สื่อสาร: 1 ขั้นตอนต่อข้อความ, ให้คำสั่ง copy-paste ครบ, อย่าให้ STP หาข้อมูลที่ระบบดึงเองได้, งาน Terminal ทำเอง
- ถาม STP ก่อน push ทุกครั้ง; ห้ามแตะ production

### คำถามที่ยังรอ STP
- (ไม่มี)

### ค้าง/ไอเดีย
- self_clicks.json ยังไม่ได้ทำ (click ตัวเองทำให้ข้อมูลเพี้ยน)
- callout auto-place ยังไม่ต่อ qa_assemble (ใช้พิกัดมือ)
<!-- MANUAL:END -->
