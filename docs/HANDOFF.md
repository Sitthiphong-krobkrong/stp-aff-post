# HANDOFF — สถานะล่าสุดสำหรับ session ใหม่

> generated 2026-12-12T00:49+07:00 โดย `python3 scripts/pipeline.py handoff`
> session ใหม่: อ่านไฟล์นี้ก่อน แล้วค่อยอ่าน `rules/core.md` + ไฟล์ stage ที่จะทำ

## AUTO (จาก script)

### Git
- branch: `main`
- uncommitted:
```
 M data/ab_state.json
 M rules/lifecycle.md
 M rules/video.md
 M scripts/fb_post.py
 M scripts/install_launchd.sh
 M scripts/offer_snippet.py
 M scripts/review_sheet.py
?? assets/rooms/archive/
?? assets/rooms/review.jpg
?? ops/launchd/com.stp.picks.reel-watch.plist
?? scripts/flow_prep.py
?? scripts/reel_watch.py
?? scripts/snippet_open.py
?? tests/test_assist_scripts.py
?? tests/test_reel_watch.py
```
- unpushed: (none/unknown)
- recent commits:
```
ce53d59 docs: refresh handoff state and note .venv is ignored
367eb87 docs: align README, lifecycle rules and CLAUDE.md with current code
4492a3c docs: update room library status, pytest venv and handoff state
6246d25 feat: lived-in room library style with props and approved plates
3a7888f fix: place codex prompt before variadic -i in room plate gen
```

### Pipeline status
```
=== Pack Plan (ใครต้องลงมือ + คำสั่ง) ===
  batch: ref_512=6, sub_id_link=11 (รวม 17 pack)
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
  [STP] 18779567181-เครื่องมือตาไก่-1-2-นิ้ว-พร้อมกล่องจัดเก: ต้องมี link A/B + offer สด
      $ python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py
  [STP] 21690604310-sj-ไม้ถูพืัน-ถังปั่นม็อบ-ไม้ถูพื้นถังปั่: ต้องมี link A/B + offer สด
      $ python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py
  [STP] 25953651073-ส่งจากไทย-ชั้นวางของติดผนัง-ห้องน้ำ-ห้อง: ต้องมี link A/B + offer สด
      $ python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py
  [STP] 1673497701-[ผ้าดี-ไม่เป็นขุย-ไม่ร้อน]--sweet-home-ร: ต้องมี link A/B + offer สด
      $ python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py
  [STP] 20076724394-【การจัดส่งไทย】56cm-ไฟโซล่าเซลล์-ไฟสนามส่: ต้องมี link A/B + offer สด
      $ python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py
  [STP] 42308983432-ราวผ้าม่านไม่ต้องเจาะ-สแตนเลส-ยืดหดได้-ก: ต้องมี link A/B + offer สด
      $ python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py
  [STP] 18910836572-ที่ตั้งโชว์สินค้า-โชว์รองเท้าตัววี-ตั้งไ: ต้องมี link A/B + offer สด
      $ python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py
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
  handoff-2026-12-19.json: 1 products, status=research_pending_manual_verification
  handoff-xf36-context.json: 2 products, status=research_pending_manual_verification

=== Candidates ===
... (+43 lines, run the command for full output)
```

### Queue (ใครต้องทำอะไรต่อ)
```
[
  {
    "package": "output/research/01-scrapes/prepare-2026-12-17/21690604310-sj-ไม้ถูพืัน-ถังปั่นม็อบ-ไม้ถูพื้นถังปั่",
    "checks": {
      "ref_512": true,
      "sub_id_link": false,
      "caption": true,
      "brief": false,
      "offer_live": true,
      "images": true
    },
    "next": "STP (export cookie ใหม่) แล้วรัน prepare ซ้ำ"
  },
  {
    "package": "output/research/01-scrapes/prepare-2026-12-17/21690604310-sj-ไม้ถูพืัน-ถังปั่นม็อบ-ไม้ถูพื้นถังปั่",
    "checks": {
      "ref_512": true,
      "sub_id_link": false,
      "caption": true,
      "brief": false,
      "offer_live": true,
      "images": true
    },
    "next": "STP (export cookie ใหม่) แล้วรัน prepare ซ้ำ"
  },
  {
    "package": "output/research/01-scrapes/prepare-2026-12-17/25953651073-ส่งจากไทย-ชั้นวางของติดผนัง-ห้องน้ำ-ห้อง",
    "checks": {
      "ref_512": true,
      "sub_id_link": false,
      "caption": true,
      "brief": false,
      "offer_live": true,
      "images": true
    },
    "next": "STP (export cookie ใหม่) แล้วรัน prepare ซ้ำ"
  },
  {
    "package": "output/research/01-scrapes/prepare-2026-12-17/25953651073-ส่งจากไทย-ชั้นวางของติดผนัง-ห้องน้ำ-ห้อง",
    "checks": {
      "ref_512": true,
      "sub_id_link": false,
      "caption": true,
      "brief": false,
      "offer_live": true,
      "images": true
    },
    "next": "STP (export cookie ใหม่) แล้วรัน prepare ซ้ำ"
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
... (+122 lines, run the command for full output)
```

### Run-log ล่าสุด
- 2026-12-12T00:47:54+07:00 pipeline lint-caption --package --sync FAIL 0.0s
- 2026-12-12T00:47:57+07:00 pipeline lint-caption --package --sync ok 0.0s
- 2026-12-12T00:48:02+07:00 pipeline render-brief --package ok 0.01s
- 2026-12-12T00:48:05+07:00 gen_images --help ok 0.01s
- 2026-12-12T00:48:07+07:00 gen_images --handoff --run --resume FAIL 0.0s
- 2026-12-12T00:48:15+07:00 pipeline room-check --package FAIL 0.01s
- 2026-12-12T00:49:11+07:00 pipeline status ok 0.05s
- 2026-12-12T00:49:11+07:00 pipeline queue ok 0.01s

## MANUAL (Claude session ที่ปิดงานเป็นคนกรอก)

<!-- MANUAL:START -->
### งานที่ทำค้างอยู่ (work in progress)
- คลังห้อง (option B): เสร็จแล้ว (2026-12-12) plate v3 สไตล์ห้องจริง approve ครบ 5 ห้อง (commit `6246d25`); ยังไม่ได้ทดสอบ gen pack จริงด้วย plate ใหม่ ให้เช็ค scene ตรงกันทั้ง 4 รูปด้วย `room-check` ตอน pack แรก; อาจต้องระวังสัดส่วนสินค้า (เช่น ชั้นวางติดผนัง) เทียบห้อง
- script ตัวเช็ค callout/สี ก่อนส่งรีวิว (overlay.py มี clamp ขอบแล้ว + auto_place_text/lint_arrow_callout เป็นตัวเสริม ยังไม่ต่อเข้า qa_assemble; auto-place ยังชอบวางทับสินค้า ใช้พิกัดมือเป็นค่าหลัก)
- self_clicks.json: ยังค้าง (คลิกตัวเองทำให้ข้อมูล click เพี้ยน)
- ntfy แจ้งเตือนมือถือ: ตั้งค่าแล้วบน Mac (`NTFY_TOPIC` ใน .env); launchd ครบ 8 job (doctor 6 OK / 2 WARN / 0 FAIL: check-ready ยังไม่มี heartbeat จะหายหลังรอบ 08:00; pack dust-mite-spray 13 ธ.ค. product_type sofa ซ้ำ ปล่อยไปตามเดิม)
- Reels candidate: ชั้นวางติดผนัง pack 17 ธ.ค. 21:00 VSS 95 Tier S (ระวังสัดส่วนชั้นเทียบห้องตอน gen); มี flow-prompt ใน output/shopee-video/
- data/usage_log.jsonl เป็น log ที่ระบบเขียนเอง (ไม่ต้อง commit)
- คิวบนเพจ: รูป 15 โพสต์ (12 ธ.ค. 12:00 ถึง 18 ธ.ค. 21:00) + Reels 22:00 อีก 4; pack อยู่ใน output/scheduled/ (ready-to-post ว่างเป็นเรื่องปกติ)

### สถานะอื่นๆ (2026-12-12)
- Reels `-V` Sub ID: อยู่บน main แล้ว (`3bebbaf`, ดู rules/video.md)
- auto-schedule Reels จากโฟลเดอร์: IN PROGRESS (อีก thread กำลังทำ; working tree มีแก้ค้างใน `scripts/fb_post.py` และ `scripts/offer_snippet.py` ที่ยังไม่ commit ห้ามเก็บเข้า commit อื่น)
- Shopee Video แยกไฟล์ `.shopee.txt` / `.facebook.txt`: เป็นไฟล์ output บน Mac เท่านั้น (ไม่ใช่โค้ด) ทำโดย thread "Prepare videos for Shopee Video" สำหรับ wall-shelf (`output/shopee-video/2026-12-17-wall-shelf.*.txt` และ `~/Desktop/stp-picks/shopee-video/`); pack เก่ายังเป็น `.txt` เดียว
- test: ต้องรันด้วย venv + pytest (ดู README หัวข้อ Requirements); `python3 -m unittest` ล้ม 5 ไฟล์เพราะไม่มี pytest ไม่ใช่บั๊ก; ผล 567 passed (`.venv/` อยู่ใน .gitignore แล้ว)
- scripts/room_plates.py: แก้บั๊ก `-i` กลืน prompt แล้ว (commit `3a7888f`); gen plate ให้ทีละห้อง ไม่รันขนาน

### STP ตัดสินใจแล้วแต่ยังไม่อยู่ใน rules/
- ใช้ callout แบบลูกศร (ข้อความขาวลายมือ + เงานุ่ม) เป็นค่าเริ่มต้น; callout เดิมของ pack 12-16 ธ.ค. เก็บใน annotated_v1/ และ post.json:image_callouts_v1
- คลังห้องแบบ B (ใช้ห้องซ้ำทุก pack ให้เพจดูเป็นบ้านเดียวกัน); plate ต้องไม่ดู AI (STP 2026-12-12: v1/v2 ถูกตีกลับว่า 'ดูโคตร AI')
- ลูกศร/ข้อความต้องไม่ชิดขอบ ไม่ทับสินค้า; ชี้ถูกจุด
- ราวม่าน close-up ให้เป็นมือจับปลายราว (ไม่ถ่ายติดผนัง)
- STP อนุญาต git commit/push ใน repo นี้เมื่อสั่งแล้ว (main ถูก push ถึง `367eb87` แล้ว; งาน Reels watcher ของอีก thread ยังไม่ commit ห้ามแตะ)

### คำถามที่ยังรอ STP
- (ไม่มีคำถามค้างเรื่อง ntfy แล้ว)
- ไฟโซล่า 18 ธ.ค. 21:00: สต็อกเหลือ ~150 ชิ้น ควรเช็คสดอีกครั้งก่อนเวลาโพสต์ (ต้องผ่าน session Shopee)

### จัดระเบียบ output/ -- เสร็จแล้ว (ดู docs/OUTPUT_AUDIT.md หัวข้อ 4)
- `pipeline.py archive-pack` ใช้ได้ ย้าย 20 pack ไป output/archive/ แล้ว; Pack Plan เหลือ 1 pack (POC)
- ยังไม่ commit: archive_pack.py, tests/test_archive_pack.py, แก้ pipeline.py / pack_status.py / offer_snippet.py

### POC 1 สินค้า (session 2026-12-12 ดึกต่อเนื่อง) -- PAUSED รอ STP กลับมา
- pack: `output/research/01-scrapes/prepare-2026-12-19/18910836572-*` (ที่ตั้งโชว์รองเท้าตัววี, product_type `shoe_stand`, room patio, slot 19 ธ.ค. 12:00); เปลี่ยนจากไม้ถูพื้นเพราะ family mop ชน spin-mop 17 ธ.ค.
- เสร็จ: prepare, caption (lint ผ่าน), brief + render-brief; ค้าง: gen รูป (gate `offer_unverified`)
- STP ต้องทำ: `python3 scripts/snippet_open.py` -> วางใน Console affiliate -> `python3 scripts/offer_apply.py` (ครอบคลุม 8 pack จริง 14-18 ธ.ค. ด้วย) แล้วบอก "วางแล้ว"
- ต่อ: `python3 scripts/gen_images.py --handoff output/.handoff/handoff-2026-12-19.json --run --resume` -> room-check -> QA -> `review_sheet.py <pack> --notify` -> รอ STP approve -> ห้ามตั้งเวลาจริงก่อน approve
- ของใหม่ (ยังไม่ commit): `scripts/snippet_open.py`, `scripts/flow_prep.py`, `review_sheet.py --notify` (jpg), `tests/test_assist_scripts.py`; แก้ guard shop_id ใน `offer_snippet.py` packs_needing_refresh (ปนกับงาน Reels ใน working tree เดียวกัน แยก hunk ตอน commit)
- Flow: 50 เครดิต/วัน รีเซ็ต 22:00 คลิปละ ~30 = 1 คลิป/วัน ต้องใช้รูป 4 ใบ (rules/video.md ที่ว่า 50 credits/คลิปเก่าแล้ว)
- ntfy: STP subscribe แล้ว ทดสอบเด้งแล้ว
<!-- MANUAL:END -->
