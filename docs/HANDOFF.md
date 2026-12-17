# HANDOFF — สถานะล่าสุดสำหรับ session ใหม่

> generated 2026-12-16T00:51+07:00 โดย `python3 scripts/pipeline.py handoff`
> session ใหม่: อ่านไฟล์นี้ก่อน แล้วค่อยอ่าน `rules/core.md` + ไฟล์ stage ที่จะทำ

## AUTO (จาก script)

### Git
- branch: `main`
- uncommitted:
```
 M data/ab_state.json
 M docs/HANDOFF.md
?? docs/plans/before-after-pilot.md
```
- unpushed: (none/unknown)
- recent commits:
```
e766677 docs: refresh handoff auto section
e4aa1a2 docs: trim HANDOFF and archive history; slim handoff generator
e3fc031 docs: update handoff for 19-20 Dec packs
```

### Pipeline status
```
=== Pack Plan (ใครต้องลงมือ + คำสั่ง) ===
  batch: sub_id_link=1, ref_512=1 (รวม 2 pack)
  [STP] shortlist 2026-12-15 รอเลือกเลข -> python3 scripts/candidate_grid.py output/.handoff/shortlist-2026-12-15.json
  [STP] 23518919682-โฟมแท่งปักดอกไม้-โฟมทำช่อดอกไม้-แท่งโฟม-: ต้องมี link A/B + offer สด
      $ python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py
  [STP] 40022904218-โปรคู่ผิวสวย--กลูต้าซากุระพีช1ห่อ+-คอลลา: รูป listing โหลดไม่ได้
      $ python3 scripts/pipeline.py prepare --help
  สรุปที่ STP ต้องทำ (รวมเป็นรอบเดียว):
    $ python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py
    $ python3 scripts/pipeline.py prepare --help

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
... (+50 lines, run the command for full output)
```

> queue/run-log: รัน `pipeline.py queue` / `pipeline.py run-log` เอง (ไม่ใส่ที่นี่เพื่อลด token)

## MANUAL (Claude session ที่ปิดงานเป็นคนกรอก)

<!-- MANUAL:START -->
### สถานะ (15 ธ.ค.)
- ตั้งเวลาบน FB แล้วถึง 20 ธ.ค.: 19 ธ.ค. 12:00 ไฟม่านดาว (Reels pick, -V) / 19:30 กระเป๋าเครื่องสำอาง; 20 ธ.ค. 12:00 ขวดน้ำ 4L (B, -V) / 19:30 MOMOVIDA ของเล่นหมา (A)
- Pack ที่ตั้งเวลาแล้วอยู่ `output/scheduled/`; รูป text-free sync ขึ้น Drive `stp-picks-flow` (Reels เสร็จแล้วย้ายไป `_done/`)
- Spare: cat plush, pet harness, plant stake
- Reels: XF36 15 ธ.ค., roller-blind 16, wall-shelf 17 (-V ทั้งหมด); STP ลองเพิ่มเพลง FB เองใน Business Suite
- ไฟโซล่า 18 ธ.ค. 19:30 สต็อก ~150 เช็คสดก่อนโพสต์ (ต้องผ่าน session Shopee)
- pack dust-mite-spray 13 ธ.ค. product_type sofa ซ้ำ ปล่อยไปตามเดิม

### Pilot before/after (15 ธ.ค. อัปเดตท้ายวัน)
- โครง: 4 รูป ฉาก/กล้องเดียวกัน ปัญหา -> สินค้า -> ใช้ -> ผลลัพธ์; รายละเอียด `docs/plans/before-after-pilot.md`; ยังไม่แตะ FB / ไม่ลบ / ไม่ตั้งเวลาใหม่ (รอ STP สั่ง)
- ไม้ถูพื้น: STP อนุมัติ รูป1 = `generated/00-problem_v5.png`, รูป4 = `generated/05-result_v8.png` (ไฟล์ข้างๆ ยังไม่ทับชื่อ canonical); กลไกจริง: ถังสองช่อง ซ้ายล้าง ขวาตะกร้าสแตนเลสปั่น วางผ้าในตะกร้าแล้วกดด้ามลงให้หมุน (ด้ามยาว 97-125 ซม. ต้องสมสัดส่วนกับถัง)
- gen รูปแก้จากรูปในชุด: scripts ชั่วคราวใช้ `gen_images.run_codex` (timeout 900, plate = 05-result) ส่ง room_plate
- caption draft 4 ชุด: `output/drafts-captions-v2/{sharpener,roller-blind,spin-mop,wall-shelf}/caption.txt` + `all-4-captions.txt` (ผ่าน lint; hook_type "other" เสนอ tag มือเป็น moment / moment+recurring + flag before_after; รอ STP OK ก่อนทับ pack)
- ชุดจัดเรียงใหม่ + callout draft: `output/research/image-tests/pilot-ba/<ชุด>/{generated,annotated,post.json}` (ไม่เข้า git); preview `output/previews/beforeafter-v2/pilot_4sets_callouts_v2.jpg`
- STP ว่า callout "คำแปลก ไม่ธรรมชาติ และลูกศรบางรูปชี้ไม่ตรง"; v2 แก้คำ+ปลายลูกศรแล้ว (ยังไม่ยืนยัน STP; ชั้นห้องน้ำรูป3 ลูกศรอาจไม่ตรงมือ). STP สั่ง "อย่าเพิ่งแก้" รอคำตอบ/เปิด session ใหม่
- เธรดแยกที่ coordinator เปิดแล้ว: รีวิว caption, ทำ prompt Reel (ม่านม้วน Reel ต้อง regen: ดู plans/flow-prompt-roller-blind-v2.txt ใน project library)
- ยังไม่ตัดสิน: จะทับ pack ใน scheduled แล้วให้ STP ตั้งเวลาโพสต์ใหม่เอง หรือทำ package ใหม่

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

### สถานะ 16 ธ.ค. คืน (หยุดเพราะ quota สัปดาห์ ~85%, reset ศุกร์ 18 ธ.ค.)
- 18 ธ.ค. เสร็จ: โพสต์ใหม่ before/after ตั้งเวลาแล้ว (ป้าย AI ผ่าน API, STP เช็คตะกร้าแล้ว: ขึ้น) curtain-rod 12:00 = `1396554406882557_122109227181572380`, solar-light 19:30 = `1396554406882557_122109228405572380`; โพสต์เก่า 2 อันลบแล้ว (STP อนุมัติ) ; output/scheduled/2026-12-18_* ไม่ได้แก้ (ยังมี id เก่าใน post.json)
- Reel kit curtain-rod อยู่บน Drive `stp-picks-flow/2026-12-18_1200-curtain-rod/` (STP gen เอง); SWAP kit ใน `_swap/` (18 ธ.ค. สองชุด)
- โค้ด: `fb_post.py photos --replaces <old id>` (ใส่ซ้ำได้หลาย id) อยู่ branch `feat/fb-post-replaces` (cd360b5, 912f6cb); branch ที่ยังไม่ push: `feat/pack-layout-resolver`, `feat/fb-post-replaces`, `docs/before-after-plan` (ห้าม push เอง ถาม STP)
- 19 ธ.ค. ค้าง (output/packs-ba/): led-star-curtain: 4-result = hero เดิม, gen 1/2/3 เสร็จ (`images/` ยังไม่มี 1-problem/2-product/3-in-use canonical: ไฟล์อยู่ `work/1-problem.png 2-product.png 3-in-use.png`), ยังไม่ QA/callout/caption สลับ ; caption v9 ผ่าน lint ทั้ง 2 pack ; makeup-bag: 4-result = hero เดิม, work/2-product.png gen แล้วยังไม่ตรวจ, ยังไม่ gen 3-in-use/1-problem (prompt อยู่ scratchpad pr/mk3.txt mk1.txt ถ้ายังอยู่) ; เส้นตาย: โพสต์ 19 ธ.ค. 12:00 ต้องสลับ/ตั้งใหม่หลัง reset
- 20 ธ.ค. (water-bottle, dog-toy) ยังไม่เริ่ม
- gen ครั้งนี้เร็ว ~40 วิ/ใบ ~6-7k token/ใบ (ไม่ติด queue) ; prompt ต้องมีประโยค "image-generation.md ไม่จำเป็น" (codex เคยปฏิเสธ)
- หลัง reset: ทำ 19 ธ.ค. ให้จบ (QA + callout + sheet + FB ด้วย --replaces), 20 ธ.ค., แล้วค่อย flow code P1+

### อัปเดต 17 ธ.ค. — reconcile pack วันที่ 18
- ยืนยันตามรายงาน STP ใน handoff: curtain-rod 12:00 และ solar-light 19:30 ตั้งโพสต์ before/after ใหม่แล้ว; ไม่ได้ตรวจ Facebook ซ้ำในรอบนี้
- `output/scheduled/` ใช้ชุดรูป/caption จาก `output/packs-ba/` แล้ว, บันทึก FB ID ใหม่ใน post.json; solar-light เปลี่ยนชื่อ pack/slot เป็น `2026-12-18_1930-solar-light`
- สำเนา pack เดิมอยู่ `output/research/00-archive/2026-12-18/legacy-scheduled-*`; `check-ready --days 1` ผ่าน
- LaunchAgent `com.stp.picks.mark-published` ติดตั้งใหม่เฉพาะ job นี้แล้ว: 12:15, 19:45, 21:15 (รอบสุดท้ายสำหรับ pack 21:00 เดิม); `launchctl print gui/501/com.stp.picks.mark-published` แสดง trigger ครบ
<!-- MANUAL:END -->
