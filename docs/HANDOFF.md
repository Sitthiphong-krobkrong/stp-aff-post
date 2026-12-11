# HANDOFF — สถานะล่าสุดสำหรับ session ใหม่

> generated 2026-12-11T15:05+07:00 โดย `python3 scripts/pipeline.py handoff`
> session ใหม่: อ่านไฟล์นี้ก่อน แล้วค่อยอ่าน `rules/core.md` + ไฟล์ stage ที่จะทำ

## AUTO (จาก script)

### Git
- branch: `main`
- uncommitted:
```
 M data/usage_log.jsonl
?? docs/HANDOFF.md
?? scripts/analysis/fb_insights.py
```
- unpushed: (none/unknown)
- recent commits:
```
b646dc6 Merge remote-tracking branch 'origin/claude/handoff-context-alert'
22033f7 feat: auto-pick with veto window and weekly link snippet
60d6cf1 feat: add session handoff command and context-size alert hook
5417764 docs: Reels handoff and ingest via video_ingest.py
e972096 Merge remote-tracking branch 'origin/claude/project-thread-7ebsid'
```

### Pipeline status
```
=== Pack Plan (ใครต้องลงมือ + คำสั่ง) ===
  batch: ref_512=6, sub_id_link=4, qa_overlay=6 (รวม 16 pack)
  [STP] 24814615774-se:t-shirt-เสื้อเชิ้ตคอจีนผู้ชาย-แขนสั้น: รูป listing โหลดไม่ได้
      $ python3 scripts/pipeline.py prepare --help
  [STP] 41764513524-วาสลีน-โปร-เดอร์มา-โลชั่น--บอดี้แอมพูล-ไ: รูป listing โหลดไม่ได้
      $ python3 scripts/pipeline.py prepare --help
  [STP] 45505414474-sgp-magnetic-wallet-card-holder-ที่วางโท: รูป listing โหลดไม่ได้
      $ python3 scripts/pipeline.py prepare --help
  [STP] 23776181523-pupa-men-เชิ้ตคอจีนแขนยาวผ้าสาลู: รูป listing โหลดไม่ได้
      $ python3 scripts/pipeline.py prepare --help
  [STP] 24225814113-goojodoq-gfs001-พัดลมพกพา-พัดลมมือถือ-คว: ต้องมี link A/B + offer สด
      $ python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py
  [STP] 25309221594-oscrop-สายชาร์จ-ชาร์จไว-pd-30w-รองรับ-ซี: ต้องมี link A/B + offer สด
      $ python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py
  [STP] 55701359864-seagull-ซิลิโคนรองหม้อทอดไร้น้ำมัน-(เทา): รูป listing โหลดไม่ได้
      $ python3 scripts/pipeline.py prepare --help
  [STP] 22468797144-[จัดให้-2-กระปุก]🌶️น้ำพริกไข่มันกุ้ง+น้ำ: รูป listing โหลดไม่ได้
      $ python3 scripts/pipeline.py prepare --help
  [STP] 48204293835-[พร้อมส่ง]-monchhichi--wallet-ms-ที่ใส่บ: ต้องมี link A/B + offer สด
      $ python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py
  [STP] 54602917891-twostar-เสื้อแจ็คเก็ตบอมเบอร์เรียบๆ-สำหร: ต้องมี link A/B + offer สด
      $ python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py
  [AI] 18779567181-เครื่องมือตาไก่-1-2-นิ้ว-พร้อมกล่องจัดเก: visual QA + callout + overlay แล้ว dry-run
      $ python3 scripts/pipeline.py qa --help  # pack: output/research/01-scrapes/prepare-2026-12-17/18779567181-เครื่องมือตาไก่-1-2-นิ้ว-พร้อมกล่องจัดเก
  [AI] 21690604310-sj-ไม้ถูพืัน-ถังปั่นม็อบ-ไม้ถูพื้นถังปั่: visual QA + callout + overlay แล้ว dry-run
      $ python3 scripts/pipeline.py qa --help  # pack: output/research/01-scrapes/prepare-2026-12-17/21690604310-sj-ไม้ถูพืัน-ถังปั่นม็อบ-ไม้ถูพื้นถังปั่
  [AI] 25953651073-ส่งจากไทย-ชั้นวางของติดผนัง-ห้องน้ำ-ห้อง: visual QA + callout + overlay แล้ว dry-run
      $ python3 scripts/pipeline.py qa --help  # pack: output/research/01-scrapes/prepare-2026-12-17/25953651073-ส่งจากไทย-ชั้นวางของติดผนัง-ห้องน้ำ-ห้อง
  [AI] 1673497701-[ผ้าดี-ไม่เป็นขุย-ไม่ร้อน]--sweet-home-ร: visual QA + callout + overlay แล้ว dry-run
      $ python3 scripts/pipeline.py qa --help  # pack: output/research/01-scrapes/prepare-2026-12-18/1673497701-[ผ้าดี-ไม่เป็นขุย-ไม่ร้อน]--sweet-home-ร
  [AI] 20076724394-【การจัดส่งไทย】56cm-ไฟโซล่าเซลล์-ไฟสนามส่: visual QA + callout + overlay แล้ว dry-run
      $ python3 scripts/pipeline.py qa --help  # pack: output/research/01-scrapes/prepare-2026-12-18/20076724394-【การจัดส่งไทย】56cm-ไฟโซล่าเซลล์-ไฟสนามส่
  [AI] 42308983432-ราวผ้าม่านไม่ต้องเจาะ-สแตนเลส-ยืดหดได้-ก: visual QA + callout + overlay แล้ว dry-run
      $ python3 scripts/pipeline.py qa --help  # pack: output/research/01-scrapes/prepare-2026-12-18/42308983432-ราวผ้าม่านไม่ต้องเจาะ-สแตนเลส-ยืดหดได้-ก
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
  handoff-2026-12-17.json: 2 products, status=research_pending_manual_verification
  handoff-2026-12-18.json: 2 products, status=research_pending_manual_verification
  handoff-xf36-context.json: 2 products, status=research_pending_manual_verification

=== Candidates ===
  2026-12-13: 1 candidates
  2026-12-14: 1 candidates
  2026-12-15: 1 candidates
... (+39 lines, run the command for full output)
```

### Queue (ใครต้องทำอะไรต่อ)
```
[
  {
    "package": "output/research/01-scrapes/prepare-2026-12-17/21690604310-sj-ไม้ถูพืัน-ถังปั่นม็อบ-ไม้ถูพื้นถังปั่",
    "checks": {
      "ref_512": true,
      "sub_id_link": true,
      "caption": true,
      "brief": true,
      "offer_live": true,
      "images": true
    },
    "next": "AI: visual QA + callout แล้ว overlay"
  },
  {
    "package": "output/research/01-scrapes/prepare-2026-12-17/21690604310-sj-ไม้ถูพืัน-ถังปั่นม็อบ-ไม้ถูพื้นถังปั่",
    "checks": {
      "ref_512": true,
      "sub_id_link": true,
      "caption": true,
      "brief": true,
      "offer_live": true,
      "images": true
    },
    "next": "AI: visual QA + callout แล้ว overlay"
  },
  {
    "package": "output/research/01-scrapes/prepare-2026-12-17/25953651073-ส่งจากไทย-ชั้นวางของติดผนัง-ห้องน้ำ-ห้อง",
    "checks": {
      "ref_512": true,
      "sub_id_link": true,
      "caption": true,
      "brief": true,
      "offer_live": true,
      "images": true
    },
    "next": "AI: visual QA + callout แล้ว overlay"
  },
  {
    "package": "output/research/01-scrapes/prepare-2026-12-17/25953651073-ส่งจากไทย-ชั้นวางของติดผนัง-ห้องน้ำ-ห้อง",
    "checks": {
      "ref_512": true,
      "sub_id_link": true,
      "caption": true,
      "brief": true,
      "offer_live": true,
      "images": true
    },
    "next": "AI: visual QA + callout แล้ว overlay"
  },
  {
    "package": "output/research/01-scrapes/prepare-2026-12-08/41764513524-วาสลีน-โปร-เดอร์มา-โลชั่น--บอดี้แอมพูล-ไ",
    "checks": {
      "ref_512": false,
      "sub_id_link": false,
      "caption": false,
      "brief": false,
      "offer_live": false,
      "images": false
    },
    "next": "script/STP (ดาวน์โหลดรูป listing ไม่ได้)"
... (+110 lines, run the command for full output)
```

### Run-log ล่าสุด
- 2026-12-11T15:00:03+07:00 pipeline mark-scheduled --date ok 0.01s
- 2026-12-11T15:00:04+07:00 pipeline mark-scheduled --date ok 0.01s
- 2026-12-11T15:04:45+07:00 pipeline status ok 0.1s
- 2026-12-11T15:04:45+07:00 pipeline queue ok 0.0s
- 2026-12-11T15:04:45+07:00 pipeline handoff ok 0.29s
- 2026-12-11T15:04:47+07:00 pipeline handoff --help ok 0.01s
- 2026-12-11T15:05:00+07:00 pipeline status ok 0.04s
- 2026-12-11T15:05:00+07:00 pipeline queue ok 0.0s

## MANUAL (Claude session ที่ปิดงานเป็นคนกรอก)

<!-- MANUAL:START -->
### งานที่ทำค้างอยู่ (work in progress)
- คลังห้อง (option B): ยังไม่เริ่ม; gen environment plate 4-5 ห้อง (living room, kitchen, bedroom, bathroom, balcony) ให้ STP OK ภาพรวมเดียว แล้วบันทึก mapping product_type -> room + อัปเดต rules/image.md และ gen step ให้ใช้ plate เป็น reference ทั้ง 4 ใบ
- script ตัวเช็ค callout/สี ก่อนส่งรีวิว (overlay.py มี clamp ขอบแล้ว + auto_place_text/lint_arrow_callout เป็นตัวเสริม ยังไม่ต่อเข้า qa_assemble; auto-place ยังชอบวางทับสินค้า ใช้พิกัดมือเป็นค่าหลัก)
- self_clicks.json: ยังค้าง (คลิกตัวเองทำให้ข้อมูล click เพี้ยน)
- ntfy แจ้งเตือนมือถือ: เสนอแล้ว STP ยังไม่ตัดสินใจ
- scripts/analysis/fb_insights.py ยังไม่ได้ commit (STP ยังไม่สั่ง); data/usage_log.jsonl เป็น log ที่ระบบเขียนเอง
- คิวบนเพจ: รูป 15 โพสต์ (12 ธ.ค. 12:00 ถึง 18 ธ.ค. 21:00) + Reels 22:00 อีก 4; pack อยู่ใน output/scheduled/ (ready-to-post ว่างเป็นเรื่องปกติ)

### STP ตัดสินใจแล้วแต่ยังไม่อยู่ใน rules/
- ใช้ callout แบบลูกศร (ข้อความขาวลายมือ + เงานุ่ม) เป็นค่าเริ่มต้น; callout เดิมของ pack 12-16 ธ.ค. เก็บใน annotated_v1/ และ post.json:image_callouts_v1
- คลังห้องแบบ B (ใช้ห้องซ้ำทุก pack ให้เพจดูเป็นบ้านเดียวกัน)
- ลูกศร/ข้อความต้องไม่ชิดขอบ ไม่ทับสินค้า; ชี้ถูกจุด
- ราวม่าน close-up ให้เป็นมือจับปลายราว (ไม่ถ่ายติดผนัง)
- STP อนุญาต git commit/push ใน repo นี้เมื่อสั่งแล้ว (main ถูก push ถึง b646dc6 แล้ว)

### คำถามที่ยังรอ STP
- ตัดสินเรื่อง ntfy แจ้งเตือนมือถือ
- ต้องการ commit fb_insights.py ไหม
- ไฟโซล่า 18 ธ.ค. 21:00: สต็อกเหลือ ~150 ชิ้น ควรเช็คสดอีกครั้งก่อนเวลาโพสต์ (ต้องผ่าน session Shopee)
<!-- MANUAL:END -->
