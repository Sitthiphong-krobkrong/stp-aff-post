# PLAN: ย้าย before/after เข้า pipeline จริง (DRAFT รอ STP review)

> draft 16 Dec 2026; แก้ความขัดกัน 4 จุด 17 Dec 2026 (gate, lifecycle, เวลา, -V) | P0-P7 ยังไม่ implement ทั้ง flow | อ้างอิง pilot: `output/packs-ba/` (HANDOFF.md, pilot-4sets-final.md, RULE-PROPOSAL-universal-reel.md) + `docs/plans/before-after-pilot.md`
> ทุก "ก่อนทำ" ในเอกสารนี้ = ต้องรอ STP OK (ตามกฎ plan first, OK before code)

## A. FLOW เต็ม scrape -> measurement (ฉบับตัดสิน; ข้อ 1-1.1 ด้านล่างเป็นรายละเอียดเสริม)

สรุปเทียบ as-is / to-be ทีละ step + diagram + gap list: `docs/plans/as-is_to-be.md` (เกณฑ์ละเอียดยึดหัวข้อ A นี้)

ป้าย: [SAME] เหมือนเดิม | [CHG] ของเดิมแต่เปลี่ยน | [NEW] ใหม่ | ผู้ทำ: SYS=script (0 token) / AI=Claude / STP
กฎกลาง: regen รูปชุดเดียวกันได้ไม่เกิน 2 รอบ (รอบที่ 3 = หยุดแจ้ง STP ไม่ gen เงียบๆ) ; ไม่ผ่าน gate = STP ไม่เห็นชุดนั้น ; ทุกผลลัพธ์ gate เขียนลง qa-report.md ใน pack + run_log

### A.0 ภาพรวม

```
 [SAME] 1 scrape ──> 2 filter ──> 3 shortlist ──> 4 links A/B + -V
                                                      │
 [CHG]  5 brief v2 (problem/product/in-use/result)  ◄─┘
          │ G1
 [NEW]  6 gen WAVE 1 (2-product, 3-in-use) ── G2 ──┐ fail: regen เฉพาะใบ
          │                                         │
 [NEW]  7 gen WAVE 2 (1-problem, 4-result แก้จากรูป wave 1)
          │
 [CHG]  8 image QA  G3 scene-lock/สัดส่วน/ปัญหา-ผลตรงกัน + G4 crop มือถือ
          │
 [CHG]  9 callout story 4 ใบ ── 10 callout QA G5
          │
 [CHG] 11 caption: โพสต์ v9 + Shopee (+ Reel -V เฉพาะ Reel pick) ── 12 caption QA G6
          │
 [CHG] 13 check-pack + qa-report G1-G6 ── G8 ── 14 STP preview (G9)
          │ OK
 [CHG] 15 ตั้งเวลา FB (ชุดใหม่) หรือ STP สลับในโพสต์เดิม ── 16 AI label + ตะกร้า Shopee
          │
 [CHG] 17 drive-sync (images/ + prompt + captions)
          │
 [NEW] 18 Flow clip (Start=1, End=4) ── 19 clip QA G7 ── 20 ตั้งเวลา Reel 20:30 (-V)
          │                                              └─ 21 Shopee Video (STP มือ)
 [CHG] 22 measurement: export click+conversion ── import ── report แยก layout ba vs legacy
```

### A.1 ตารางทีละ step

#### 1 Scrape [SAME]
- ผู้ทำ: STP paste snippet ใน Console affiliate.shopee.co.th (~40 วิ) ; SYS import
- Input: คำสั่ง `offer_snippet.py --link-date <วัน> ...` (weekly ntfy อาทิตย์ 18:00 ส่งคำสั่ง paste ล่วงหน้า 7 วัน)
- Output: `offer-scrape-<date>.json` (สินค้า + rating + รูป listing) -> `run_scrape.py --import`
- Gate: ไฟล์ import ได้ ทุกรายการมี item_id/ราคา/ยอดขาย/rating/รูป
- Fail: paste ไม่ครบ/anti-bot -> STP ทำซ้ำ 1 ครั้ง ไม่มีทางยิง GraphQL เอง; ยังไม่ได้ = ใช้ spare ในคลัง
- Limit: ~40 วิ/ครั้ง; ห้าม headless/cookie ยิงเอง

#### 2 Filter [CHG]
- ผู้ทำ: SYS (`product_select.py`, `check-candidate`) ; [NEW] ตัวกรอง "เล่าเป็นก่อน/หลังได้"
- Input: รายการ scrape
- Output: รายการที่ผ่าน + เหตุผลที่ตก
- Gate เดิม: first_sale ราคา 100-400, ยอดขาย >= 5k, rating >= 4.8, ของใช้ในบ้านทั่วไป (ไม่ craft/ดอกไม้/อะไหล่/B2B/อาหารเสริม), ไม่ซ้ำ product_type, ไม่รีโพสต์ 14 วัน, ไม่ blocklist (ชั้นวางรองเท้า)
- Gate ใหม่ (ba-fit): ต้องตอบได้ 3 ข้อ ก่อนเข้า shortlist: (1) มี "ปัญหา" ที่ถ่ายเป็นภาพได้โดยไม่มีสินค้าเรา (2) มี "ผลลัพธ์" ที่เห็นในภาพเดียว (3) ถ่ายได้ในห้องของ room library; ตอบไม่ได้ = ไม่เสนอ (เช่น ของที่ผลไม่เห็นด้วยตา)
- Fail: ตก = ไม่เข้า shortlist ; ไม่มีตัวเหลือพอ -> แจ้ง STP ว่าต้อง scrape เพิ่ม
- Limit: 0 token

#### 3 Shortlist [SAME]
- ผู้ทำ: SYS ทำ grid (`candidate_grid.py`, `daily-shortlist`) ; STP เลือกเลข ; veto ได้ก่อน veto_deadline (`pipeline.py veto`)
- Output: `output/.handoff/shortlist-<date>.json` + grid.jpg ; เสนอ Reel pick (VSS) 1 ตัว/วัน พร้อมธง "motion ปลอดภัย/ทิศชัด" [NEW]
- Gate: ครบจำนวนวัน/slot (12:00 + 19:30) ; วันเดียวกัน A กับ B
- Fail: STP ไม่ตอบก่อน deadline -> auto-prepare ใช้ลำดับที่ระบบเลือก (กฎเดิม ไม่เปลี่ยน)

#### 4 Links A/B + -V [SAME]
- ผู้ทำ: STP paste snippet (one paste) ; SYS apply (`offer_apply.py`)
- Output: product.json: `affiliate_link`, `sub_id`, `ab_variant`, `video_affiliate_link`, `video_sub_id` (-V เฉพาะตัวที่เป็น Reel pick), offer สดตรวจแล้ว
- Gate: `verify_link`: ปลายทาง item_id ตรง, Sub ID ถูกรูปแบบ, ราคา/สต็อก/ค่าคอมสดผ่าน
- Fail: ลิงก์ผิด/ราคาเปลี่ยน -> ห้ามเข้า brief ; สลับ spare
- Limit: ทำทีเดียวทั้งสัปดาห์

#### 5 Brief v2 [CHG]
- ผู้ทำ: AI (Opus; ดูรูปจริงก่อน) ; SYS validate + render
- Input: product.json, original/ref-512.webp, room plate, hook caption (ต้องรู้ปัญหาก่อน)
- Output: brief.json (`layout: ba-v1`, shots.problem/product/in_use/result, edit_base, changes.problem/changes.result, action_direction, ขนาดจริงจาก listing) -> `render-brief` -> image-generation.md (prompt 4 ใบ)
- Gate G1 (SYS validate + ตา): ปัญหาไม่มีสินค้าเรา และตรง hook ; ผลตอบปัญหาตรงๆ ; ไม่มีคำใน never-list ของห้อง ; ไม่บังคับ % ; in_use มีมือ action จริง ; ผลไม่ overclaim
- Fail: แก้ brief แล้ว validate ใหม่ (ไม่จำกัด เพราะไม่เสียเครดิต) ; สินค้าที่เล่าไม่ได้จริง -> กลับ step 2 สลับ spare
- Limit: 0 gen cost

#### 6 Gen WAVE 1: 2-product + 3-in-use [CHG]
- ผู้ทำ: SYS (`gen_images`, codex image_gen ขนาน 2 ใบ)
- Input: prompt จาก image-generation.md + ref-512 + room plate
- Output: `images/2-product.png`, `images/3-in-use.png` (text-free)
- Gate G2 (pre_qa + ตา): ฉากตรง plate (room-check) ; สี/รูปทรงสินค้าตรง ref ; สัดส่วนจริง ; ไม่มีหน้าคน/โลโก้/ตัวหนังสือปลอม ; สินค้าอยู่กลางภาพ (ใบ 2)
- Fail: regen เฉพาะใบที่ตก (auto retry 2 ครั้ง/ใบเมื่อไฟล์ไม่เกิด + ไม่เกิน 2 รอบ regen เพราะ QA) ; เกิน = หยุดแจ้ง STP
- Limit: timeout ต่อใบ ~120-240 วิ (ปรับตามที่วัด) ; ห้ามเริ่ม wave 2 ถ้า G2 ไม่ผ่าน (กันเสียเวลา edit 900 วิ)

#### 7 Gen WAVE 2: 1-problem + 4-result [NEW]
- ผู้ทำ: SYS (codex edit mode, รันเบื้องหลัง)
- Input: รูป wave 1 ที่ผ่าน (edit_base) + changes.problem / changes.result ("Edit the attached scene... keep EXACTLY same room/window/props/camera/light. Change only...")
- Output: `images/1-problem.png`, `images/4-result.png`
- Gate: ไฟล์เกิด + ขนาด/สัดส่วนถูก (ตรวจใน step 8)
- Fail: retry ไฟล์ไม่เกิด 2 ครั้ง ; ล้มครบ -> ntfy "gen รูปล้ม" (ของเดิม) ; ไม่ gen ต่อ
- Limit: timeout >= 900 วิ/ใบ (ของเดิม 120 วิ ใช้ไม่ได้กับ edit) ; ใช้เวลา 2 wave -> auto-prepare 19:35 ต้องเผื่อ (วัดเวลาจริงก่อนตั้ง SLA)

#### 8 Image QA [CHG]  (G3 + G4)
- ผู้ทำ: SYS (pre_qa/room_check + scene-lock 1 vs 4 + crop-sim) แล้ว AI ดู sheet รวม 1 call (เปิดรายใบเฉพาะใบที่ script/สายตา flag; ดูข้อ 10)
- Output: `qa-report.md` (ผลต่อใบ) ; `work/` เก็บรูปที่ตก
- Gate G3 (ผ่านทุกข้อ): (a) 4 ใบฉากเดียวกัน หน้าต่าง/กรอบ/ของประกอบ/มุมกล้อง/แสงตรง (b) สัดส่วนสินค้า-ของรอบตัวสมเหตุสมผลทุกใบ (c) ใบ 1 เห็นปัญหาจริง ไม่เวอร์ ไม่ใช่ภาพสะอาด และ "ไม่มีสินค้าเรา" (d) ใบ 4 ตอบใบ 1 ตรง เห็นผลเต็ม (e) ไม่มีโลโก้/ตัวหนังสือปลอม/หน้าคน (f) ไม่ติด BLOCKLIST
- Gate G4: วัตถุหลักและผลลัพธ์ของใบ 3-4 อยู่ใน safe-zone มือถือ (ค่าวัดจากแคป feed จริง; ก่อนวัดใช้ค่าชั่วคราวและติดป้าย "ยังไม่ยืนยัน")
- Fail: regen เฉพาะใบที่ตก (ใบ 1/4 -> wave 2 ซ้ำ ; ถ้าฉากเพี้ยนที่ฐาน -> wave 1) ; 2 รอบแล้วยังไม่ผ่าน -> หยุด แจ้ง STP ว่าจะสลับสินค้า/ใช้ชุดเดิม
- Limit: gen เพิ่มได้ <= 2 รอบ/ชุด

#### 9 Callout story [CHG]
- ผู้ทำ: AI (Sonnet) เขียน + ตำแหน่ง ; SYS overlay
- Input: images/ ผ่าน G3-G4 ; caption hook
- Output: post.json (callouts 4 ใบ key = role) ; `annotated/1-problem.png ... 4-result.png`
- กติกา: 1 ข้อความ/ใบ <= 2 บรรทัด ; ใบ 1 = ปัญหา ; ใบ 2 ขึ้น "เลย..." ; ใบ 3 = วิธีใช้ ; ใบ 4 = ผลที่เห็นในภาพ ; ภาษาเพื่อนเล่า

#### 10 Callout QA [CHG] (G5)
- ผู้ทำ: SYS callout-lint + AI ดูรูปจริง
- Gate: ปลายลูกศรอยู่บนเป้าที่พูดถึง ; ไม่ทับ/ไม่แตะสินค้าและโลโก้ ; อยู่ใน safe-zone ; ไม่ชนกันเอง ; ไม่มีคำเขียน/overclaim (config/callout_words.json) ; อ่าน 1>2>3>4 ต่อกันเป็นเรื่องเดียว ; ข้อความไม่ล้นกรอบ
- Fail: แก้ข้อความ/ตำแหน่งแล้ว overlay ใหม่ (ไม่ regen รูป ไม่เสียเครดิต) ; แก้ไม่ลง 3 รอบ -> ย้อนดูว่ารูปวางที่ว่างไม่พอ = regen ใบนั้น (นับในโควตา 2 รอบ)

#### 11 Caption x3 [CHG]
- ผู้ทำ: AI (Sonnet) ; template เติมโดย SYS
- Output: `caption.txt` (v9: hook ปัญหา > "เลยลองดู...ตัวนี้" > "...เดิม แต่..." > CTA > เว้นบรรทัด > hashtag > พิกัดสินค้า: link A/B ; ไม่ emoji ไม่ bullet ; ~265-315 ตัว) ; `reel-caption.txt` (สั้นกว่า, link -V เฉพาะ Reel pick) ; `shopee-caption.txt` (CAPTION/SEARCH/LINK)
- เขียนทั้ง 3 พร้อมกัน หลังรู้ว่ารูป/callout ผ่านแล้ว (กัน caption อ้างของที่ภาพไม่มี)

#### 12 Caption QA [CHG] (G6)
- ผู้ทำ: SYS `lint-caption` โหมด ba + check-pack
- Gate: ตามรูปทรง v9 ครบ ; ยาว 265-315 (ล้ม = warning ก่อน, 1 สัปดาห์แรก) ; emoji = 0 ; ไม่มี bullet ; ไม่มี BANNED_PHRASE ; ลิงก์ A/B ตรง product.json ; เฉพาะ Reel pick ต้องมี reel-caption และ -V ที่ verify แล้ว ; shopee มี 3 หัวข้อ ; hook ตรงใบ 1 ; "ของเดิม แต่" ตรงใบ 4 ; ไม่สั่งให้ "ดูรูปแรก/สุดท้าย"
- Fail: แก้แล้ว lint ซ้ำ (ไม่จำกัด 0 เครดิต)

#### 13 Final check [CHG] (G8)
- ผู้ทำ: SYS `check-pack`
- Gate: images 4 + annotated 4 + caption.txt + shopee-caption.txt (+ reel-caption.txt เฉพาะ Reel pick) + post.json image_paths + product.json link/Sub ID/ab_variant ครบ + qa-report.md G1-G6 ผ่านทั้งหมด; G7 ตรวจแยกก่อนเผยแพร่ Reel ไม่บล็อกโพสต์รูป
- Fail: ไม่ผ่าน = ชุดไม่เข้า preview

#### 14 STP preview [CHG] (G9)
- ผู้ทำ: STP ดู review sheet (ntfy มือถือ) ; ดูเฉพาะชุดที่ผ่าน G8
- Output: OK / ขอแก้ (ระบุใบ) / ตีกลับ
- Fail: ขอแก้ = กลับ step ที่เกี่ยวข้อง (ข้อความ=10/12 ; รูป=8) ; ตีกลับ = สลับสินค้า
- Limit: ต้อง OK ก่อนเวลาโพสต์ >= 12 ชม. (เผื่อ regen 1 รอบ)

#### 15 ตั้งเวลา/สลับบน FB [CHG]
- ผู้ทำ: ชุดใหม่ = SYS `fb_post --live` เมื่อ STP สั่ง ; โพสต์ที่ตั้งไว้แล้ว (18-20 ธ.ค.) = STP สลับรูป+caption เองใน Business Suite (ไม่ลบ ไม่มีโพสต์ซ้ำ)
- Input: annotated/ ตาม post.json image_paths + caption.txt
- Output: pack ใหม่ที่ผ่าน QA อยู่ `output/ready-to-post/` จนตั้งเวลาแล้วจึง `mark-scheduled` ย้ายไป `output/scheduled/`; post.json fb_scheduled (+ fb_scheduled_prev เมื่อสลับ)
- Gate: ก่อนสั่ง --live: dry-run แสดงรูป 4 ใบถูกลำดับ/ถูกชุด ไม่ใช่ images/ (ตัวหนังสือไม่มี) ; <= 2 โพสต์รูป/วัน ; เวลา 12:00/19:30 ; ลิงก์ในโพสต์ = affiliate_link
- Fail: API ล้ม = ห้าม retry เกิน 4 ครั้ง ของ git/ntfy แจ้ง ; ห้ามลบอะไรบน FB โดยไม่มีคำสั่ง STP ชัด
- Limit: โพสต์รูป 12:00 + 19:30 ; ต้องสลับเสร็จก่อนเวลาโพสต์ (ไม่ทัน = โพสต์แบบเดิมวันนั้น)

#### 16 AI label + ตะกร้า Shopee [SAME]
- ผู้ทำ: รูป = SYS ใส่ is_ai_generated ตอนสร้าง ; ตะกร้า Shopee ขึ้นอัตโนมัติ ; Reel + โพสต์ที่ STP สลับมือ = STP ใส่ป้าย AI เอง (ตรวจบนแอปมือถือ)
- Gate: เปิดโพสต์บนมือถือเห็นป้าย AI + ตะกร้า
- Fail: ไม่เห็น -> STP เพิ่มมือ ; บันทึก fb_manual_pending

#### 17 Drive-sync [CHG]
- ผู้ทำ: SYS `drive-sync` (rclone gdrive) ; STP ต่ออายุ token ~7 วัน
- Output: Drive `stp-picks-flow/<pack>/` ตามข้อ 12.1 (STP อนุมัติโครงนี้ 16 ธ.ค.): 1-start-problem.png, 2-end-result.png, prompt.txt, reel-caption.txt, shopee-caption.txt, PHONE.txt, extra/ (2-product, 3-in-use, prompt-4img.txt)
- Gate: 2 รูปหลักครบ ไม่มี annotated ; ไฟล์ข้อความครบ ; ไม่มี token/ความลับ
- Fail: token หมดอายุ -> ntfy ให้ STP ต่อ ; ล้ม = ข้าม ไม่บล็อกโพสต์รูป (best-effort เดิม)

#### 18 Flow clip [NEW flow]
- ผู้ทำ: STP กด Generate ใน Flow (ไม่มี API) ; AI/SYS เตรียม reel-prompt ให้ (before-after-v1)
- Input: images/1-problem (Start) + images/4-result (End) ; prompt ระบุทิศทางเดียว ห้ามย้อน ; ห้าม annotated
- Output: video/<clip>.mp4 ; ไฟล์ลง ~/Desktop/stp-picks (ไม่ sync Drive)
- Settings ตายตัว: 9:16, 10 วินาที, 720p, output 1 (~30 credits/คลิป เท่ากันทั้ง 2 account)
- Limit: 2 account สลับกัน (STP 16 ธ.ค.): 50 credits/วัน/account reset 22:00 ; ~30/คลิป -> gen ได้ ~2 ครั้ง/วันรวม (1 ครั้ง/account ; เครดิตเหลือ ~20 ไม่พอรอบที่ 2 ใน account เดิม) ; Reel/Shopee Video ยัง 1 สินค้า/วัน (STP) -> ครั้งที่ 2 = retry ของสินค้าเดิม หรือเตรียมคลิปวันถัดไป ; gen หลัง 22:05 ; เลือก pack ที่ได้คลิปด้วย VSS + motion ปลอดภัย (ไฟเปิด/ม่านลง/ของขึ้นชั้น ดี ; มีดผ่านช่อง/ตะกร้าปั่น/ของเหลว -> hard-cut)
- Fail: ดู step 19 ; ห้ามกดซ้ำด้วย prompt เดิม (retry ต้องเปลี่ยนอะไรสักอย่างเสมอ: โหมด A->B/hard-cut, ตัดประโยคเสี่ยง, แก้ทิศ)

#### 19 Clip QA [CHG] (G7)
- ผู้ทำ: SYS `video_ingest qa` (ความยาว 8-10s+, 9:16, ขนาด, codec) + AI/STP ดูคลิป
- Gate: เฟรมแรก = ปัญหา (ไม่มีสินค้าเรา) ; ทิศ action ถูกตลอดคลิป (เช่น ม่านลงอย่างเดียว) ; เฟรมท้าย = ผลลัพธ์ ; สินค้าไม่เพี้ยน ; ไม่มี text/ลูกศร/crossfade ; ไม่มี music/dialogue
- Fail: ไม่ผ่าน = ส่งภาพ/คลิปให้ดูก่อน แล้ว retry ได้ 1 ครั้งในวันเดียวกันด้วย account ที่ 2 โดยต้องแก้ prompt/โหมด (ไม่ใช้ prompt เดิมซ้ำ) ; ไม่ผ่านทั้ง 2 ครั้ง = ข้าม Reel pack นี้ (ไม่กระทบโพสต์รูป) ลองใหม่หน้าต่าง credits ถัดไป (ห้าม gen รอบที่ 3 ในวันเดียวกัน)

#### 20 ตั้งเวลา Reel [CHG: STP อัปเอง เพราะใส่เพลง (STP 16 ธ.ค.)]
- ผู้ทำ: STP อัปคลิปเองใน Facebook/Business Suite + ใส่เพลง + ป้าย AI + ตะกร้า Shopee ; SYS ช่วยเตรียม reel-caption.txt (ลิงก์ -V) ให้ copy ; `reel_watch`/`fb_post reel` auto ไม่ใช้ (REEL_AUTO_LIVE ปิด)
- Input: คลิปที่ผ่าน G7 + reel-caption.txt (-V)
- Gate: -V มี + Sub ID ลงท้าย -V ; ไม่ตั้งซ้ำ ; slot 20:30 ว่าง ; ใช้ reel-caption.txt ของ pack (ชนะ caption.replace เดิม)
- Fail: fail closed (ไม่มี/ผิด -V = ห้ามโพสต์) ; ป้าย AI + ตะกร้า = STP มือ (16)
- Limit: 20:30 / 1 Reel ต่อวัน

#### 21 Shopee Video [SAME]
- ผู้ทำ: STP โพสต์เอง (ไม่มี API ไม่มี Sub ID) ใช้คลิปเดียวกับ Reel + shopee-caption.txt + checklist `videos/SHOPEE_VIDEO_CHECKLIST.md`
- Gate: ติดสินค้าในแอปถูกตัว ; ข้อความมี SEARCH keyword
- Fail: ข้ามได้ ไม่กระทบอย่างอื่น

#### 22 Measurement [CHG]
- ผู้ทำ: STP export Click report + Conversion report จาก Affiliate Portal วางใน `click-reports/` (ทำทุกอาทิตย์ ตามสัปดาห์) ; SYS import (`import-reports`, launchd) + `ab-report` + `weekly-report`
- Output: รายงาน [NEW] แยก `layout` (ba-v1 vs legacy) และ hook type ; pilot 4 ชุด = ชุดวัด ; แยก คลิกรูป A / รูป B / Reel (-V)
- Gate: export ครอบช่วงวันของโพสต์ (ข้อมูลตอนนี้หยุดที่ 9 ธ.ค. -> ต้อง export ใหม่ก่อนวัด) ; เทียบเมื่อมีโพสต์ >= 3 ต่อกลุ่ม (n เล็ก = สัญญาณ ไม่ใช่ข้อสรุป)
- Fail: ไม่มีไฟล์ใหม่ = รายงานบอกชัดว่า "ข้อมูลหยุดที่วัน X" ไม่เดา
- Limit: ทำเช็กทุกอาทิตย์ ; ตัดสินเปลี่ยนมาตรฐานต่อเมื่อ reach/click เทียบ legacy ได้ >= 1-2 สัปดาห์

### A.2 เทียบกับ flow ปัจจุบัน (สรุป)

```
step                  ตอนนี้                                  ใหม่
1 scrape              SAME                                    -
2 filter              gate ราคา/ยอด/rating/ของใช้บ้าน          + ba-fit (เล่าปัญหา/ผลเป็นภาพได้)  [NEW]
3 shortlist           SAME                                    + ธง Reel motion ปลอดภัย
4 links               SAME                                    -
5 brief               hero/close-up/wide/context              problem/product/in-use/result + edit_base  [CHG]
6-7 gen               4 ใบขนาน (120 วิ/ใบ)                    2 wave, wave 2 = edit (>=900 วิ)  [NEW]
8 image QA            room-check + pre_qa + ตา                + scene-lock 1 vs 4, ปัญหา/ผลตรงกัน, crop มือถือ  [CHG]
9-10 callout          ใบละข้อความ ไม่มีสคริปต์เรื่อง           สคริปต์ 4 ใบเป็นเรื่องเดียว + callout-lint  [CHG]
11-12 caption         จุดเด่น/bullet/emoji ได้ไม่เกิน 2         v9 + reel + shopee พร้อมกัน, lint ba  [CHG]
13 check-pack         lint caption + validate brief           + qa-report G1-G6 แล้วผ่าน G8 (G7 สำหรับ Reel ภายหลัง)  [CHG]
14 STP preview        ดูหลัง QA                               เห็นเฉพาะที่ผ่านครบ (เหมือนกฎเดิม แต่บังคับด้วย gate)
15 FB schedule        fb_post                                 SAME ; สลับมือสำหรับโพสต์ที่ตั้งแล้ว
16 AI label/basket    SAME
17 drive-sync         generated/ 4 ใบ + Universal prompt      images/ + reel-prompt ของ pack  [CHG]
18-19 clip            Universal prompt, 4 รูปตามลำดับ         Start/End frame + ทิศระบุ + preflight + QA 3 จุด  [NEW]
20 Reel               SAME (-V, 20:30)                        ใช้ reel-caption.txt ของ pack
21 Shopee Video       SAME (มือ)
22 measurement        ab-report ตาม hook type                 + แยก layout ba vs legacy  [CHG]
```
สถานะ: เวลาโพสต์ใหม่ใน code และความขัดกันของแผน 4 จุดแก้แล้ว; flow before/after P0-P7 ยังไม่ implement ครบ ระหว่างรอใช้วิธีทำมือตาม pilot (ข้อ 7.4) โดยยึด gate ข้างบนเหมือนกัน ผู้ตรวจเป็น AI+STP แทน script ที่ยังไม่มี

## 0. TL;DR

```
- pilot ทำมือ + script เดิม; flow ใหม่ไม่ต้องรื้อ pipeline แค่เปลี่ยน "ชุดรูป 4 role" และ "กฎ QA/callout/caption/reel" ที่ผูกอยู่ใน ~14 ไฟล์
- วิธีไม่ให้ของเก่าพัง: ใส่ field `layout` ใน pack (ไม่มี = legacy) + ที่เดียวที่รู้ชื่อไฟล์/role (pack_layout.py)
- 5 จุดเสี่ยงสุด: (1) gen 2 wave (problem/result แก้จากรูปใน pack) (2) scene-lock ใบ 1 vs 4 (3) feed มือถือตัดรูป 3-4
                 (4) Flow ~2 gen/วัน (2 account) แต่ 1 สินค้า/วัน (5) fb_post/drive_sync ที่ hardcode generated/ + 01-hero
- แนะนำ: ทำเป็น 7 phase เล็ก (ข้อ 5) ทีละ PR; ย้ายโพสต์ 18-20 ธ.ค. แบบ "ทำมือตาม pilot" ไปก่อน ไม่รอ code (ข้อ 7)
```

## 1. Target flow

```
scrape > shortlist (STP เลือกเลข) > links A/B + -V
   |
   v
brief v2 (Opus)   problem / product / in_use / result  + edit_base + action_direction
   |
   v
gen WAVE 1 (parallel):  2-product, 3-in-use      <- ref-512 + room plate (เหมือนเดิม)
   |   G2 QA wave 1 (เร็ว ถ้าไม่ผ่านไม่เสียเวลา wave 2)
   v
gen WAVE 2 (parallel):  1-problem, 4-result      <- แก้จากรูป wave 1 ของ pack เดียวกัน (edit mode, timeout >= 900s)
   |
   v
G3+G4 QA: scene-lock 1 vs 4 + สัดส่วน + safe-zone มือถือ + visual QA (ตา)  --regen เฉพาะใบที่ตก
   |
   v
callout story (4 ใบ = 1 เรื่อง)  >  overlay  >  G5 callout lint + ตา
   |
   v
caption v9 (image) + shopee-caption (+ reel-caption -V เฉพาะ Reel pick)  >  G6 caption lint (ba mode)
   |
   v
G8 check-pack + qa-report.md (G1-G6)  >  G9 STP preview (ชุดรูป)
   |
   v
(ผ่านแล้ว) STP OK  >  fb_post/สลับ FB (+AI label)  >  drive-sync
   |
   v
reel-prompt (Start=1-problem, End=4-result, direction) > Flow (2 account ~2 gen/วัน, 1 สินค้า/วัน) > G7 เช็คคลิปก่อนลง Reel
```

## 1.1 QA gates (ทุก stage มี gate; STP เห็นเฉพาะชุดที่ผ่านครบ)

```
Gate  ตรวจโดย        เกณฑ์ผ่าน                                                      ไม่ผ่าน ->
G1 brief   script+ตา  - problem ไม่มีสินค้าเรา และสื่อปัญหาตรง hook caption             แก้ brief ก่อน gen
                      - result ตอบ problem ตรงๆ (ปัญหา A -> ผล A) ไม่ใช่ภาพสินค้าตั้งเฉยๆ
                      - สัดส่วนสินค้าจริง (ขนาดจาก listing) ระบุใน brief ไม่ใช้ % บังคับ
                      - edit_base + changes ระบุสิ่งที่เปลี่ยนครบ ; validator ตาม layout ผ่าน
G2 wave 1  script+ตา  - ใบ 2-3 ฉากตรง room plate, สีสินค้า/รูปทรง/สัดส่วนตรง ref-512     regen เฉพาะใบ (ก่อนเสียเวลา wave 2)
                      - ไม่มีโลโก้/ตัวหนังสือปลอม ไม่เห็นหน้า ไม่มีของต้องห้าม (shoe rack ฯลฯ)
G3 wave 2  script+ตา  - SCENE LOCK ใบ 1-4: หน้าต่าง/กรอบ/ของประกอบ/มุมกล้อง/แสงเดียวกัน  regen ใบที่ตก
                        (script: เทียบโครงภาพ 1 vs 4 + room-check; ตา: เทียบ 4 ใบเคียงกัน)
                      - สัดส่วนจริง: สินค้าเทียบของรอบตัว (มือ/โต๊ะ/ผนัง) สมเหตุสมผล ทุกใบ
                      - ใบ 1 "เห็นปัญหาจริง" ไม่เวอร์ ไม่สะอาดเกินจนก่อน/หลังไม่ต่าง
                      - ใบ 4 ตรงกับปัญหาใบ 1 และเห็นผลเต็ม (ชั้นเต็ม มะเขือเทศหั่นสวย)
G4 มือถือ  script+ตา  - จำลอง crop feed (ข้อ 6.2): วัตถุหลัก + ผลลัพธ์ใบ 3-4 อยู่ใน safe-zone  ปรับ composition / regen
                      - ยืนยันกับ safe-zone ที่วัดจากแคป feed จริงของ pilot (ยังไม่วัด = ใช้ค่าชั่วคราว + ติดป้าย)
G5 callout script+ตา  - ลูกศรชี้ตรงเป้า (ปลายลูกศรอยู่บนสิ่งที่พูดถึง)                 แก้ตำแหน่ง/ข้อความ (ไม่ regen รูป)
                      - ไม่ทับ/ไม่แตะตัวสินค้า และไม่ทับโลโก้/ตัวหนังสือบนสินค้า
                      - callout อยู่ใน safe-zone ; ไม่ชนกันเอง
                      - ภาษาเพื่อนเล่า เชื่อมด้วย "เลย..." ไม่มีคำเขียน ไม่ overclaim (callout-lint)
                      - อ่าน 1>2>3>4 ต่อกันเป็นเรื่องเดียว (ตาอ่านต่อเนื่อง 1 รอบ)
                      - ความสอดคล้อง (เพิ่ม 16 ธ.ค. ตาม feedback pilot): (a) เรียกสิ่งเดียวกันด้วยคำเดียวทั้ง 4 ใบ (เช่น "ม่าน" ไม่สลับ "ม่านม้วน/ผ้า")
                        (b) ใบ 1 ปัญหา -> ใบ 4 พูดถึงสิ่งเดียวกันที่แก้แล้ว (มะเขือเทศเละ -> หั่นสวย) (c) คำกริยา/สรรพนาม/ระดับภาษาเหมือนกันทุกใบ (พูดปากเปล่า ไม่ปนคำเขียน)
                        (d) ข้อความทุกใบตรงกับสิ่งที่เห็นในรูปใบนั้น (ไม่พูดถึงของที่ไม่มีในภาพ) (e) ไม่ซ้ำความหมายกันระหว่างใบ (ทุกใบเพิ่มข้อมูลใหม่)
                        (f) คำที่ STP เคยตีกลับ อยู่ใน word list ถาวร (เช่น อ่างโล่ง, ขึ้นชั้น) เติมทุกครั้งที่ STP บอกว่าคำไหนแปลก
                        วิธีตรวจ: callout-lint (a,f + ความยาว) + AI Opus อ่านทั้ง 4 บรรทัดต่อกันออกเสียง 1 รอบ แล้วเขียนผลสอบ (a-e) ลง qa-report.md ; ไม่ผ่านข้อใด = แก้ข้อความ ไม่ regen รูป
G6 caption script     - caption-lint โหมด ba ผ่าน (v9 shape, 265-315 ตัว, ไม่มี emoji/bullet, hashtag, CTA, ลิงก์ A/B ตรง product.json)
                      - ไม่อ้างเกินหลักฐาน/ไม่ใช้ BANNED_PHRASE ; hook ตรงกับใบ 1 ; "ของเดิม แต่..." ตรงกับใบ 4
                      - เฉพาะ Reel pick: reel-caption ใช้ลิงก์ -V ; pack รูปที่ไม่ได้ทำ Reel ไม่ต้องมี -V ; shopee-caption มี CAPTION/SEARCH/LINK ครบ
G7 reel    script+ตา  - preflight: เฟรมแรก = 1-problem, เฟรมท้าย = 4-result, ใช้ images/ ไม่ใช้ annotated/
                      - prompt ระบุทิศทางเดียว ห้ามย้อน (เช่น ม่าน DOWNWARD only) + ไม่มี "Do not demonstrate functionality"
                      - เช็คคลิปหลัง gen 3 จุด: เฟรมแรกปัญหา / ทิศตลอดคลิปถูก / เฟรมท้ายผลลัพธ์ ก่อน ingest
                      - ไม่ผ่าน = retry 1 ครั้ง (account ที่ 2) ด้วย prompt/โหมดที่แก้แล้ว ห้ามใช้ prompt เดิมซ้ำ ; ผ่านไม่ได้ 2 ครั้ง = ข้าม Reel วันนั้น
G8 final   script     - `pipeline.py check-pack` ทั้ง pack: รูป 4 + annotated 4 + caption.txt + shopee-caption.txt (+ reel-caption.txt เฉพาะ Reel pick) + post.json image_paths + product.json ลิงก์/Sub ID ครบ
                      - สรุปผล gate G1-G6 ลงไฟล์ qa-report.md ใน pack (ใครตรวจ/ผ่านเมื่อไร/regen กี่ครั้ง); G7 บันทึกภายหลังเฉพาะ Reel pick
G9 STP     STP        - เห็นเฉพาะชุดที่ G1-G8 ผ่านครบ ผ่าน review sheet (ntfy) ; STP OK แล้วค่อยสลับ/ตั้งเวลา
```
หลักการ: gate ที่ script ตรวจได้ = deterministic 0 token (แยก error ชัด); ตรวจด้วยตาไม่ได้ข้าม (โลโก้ สัดส่วน ความเป็นเรื่องเดียว) ดูรูปจริงด้วย AI แบบประหยัด (ข้อ 10: sheet รวม 1 call ก่อน เปิดรายใบเฉพาะใบที่ถูก flag);
ชุดที่ regen เกิน 2 รอบ = หยุดแจ้ง STP ไม่ gen ต่อเงียบๆ ; ผลแต่ละ gate ล็อกใน run_log
ทำเป็นโค้ดใน: P1 (G1-G2), P2 (G3-G4), P3 (G5), P4 (G6), P5 (G7), P6/P7 (G8-G9 + qa-report)

## 2. Pack layout + role (ใช้ตาม HANDOFF)

```
<pack>/
  product.json  brief.json  post.json
  caption.txt  shopee-caption.txt  [reel-caption.txt reel-prompt.md เฉพาะ Reel pick]
  original/ (ref-512.webp)   images/ (text-free 4 ใบ)   annotated/ (+callout)   work/   video/
images/ และ annotated/:  1-problem.png  2-product.png  3-in-use.png  4-result.png
```

เทียบ role เดิม -> ใหม่

```
เดิม            ใหม่                หมายเหตุ
01-hero         2-product           reuse ได้ถ้าผ่านเกณฑ์ "ฉากเดียวกับ in-use"
02-close-up     (ตัดจากชุดโพสต์)    เก็บใน work/ เป็น spare; ความ "ทำมาดี" ย้ายไป callout ใบ 2/caption
03-wide-angle   (ตัดจากชุดโพสต์)    scale ("ใหญ่แค่ไหน") ต้องไปอยู่ใน 3-in-use framing หรือ caption (ขนาดจริงจาก listing)
04-context      3-in-use            มือทำ action จริง (กฎเดิม: เห็นแค่มือ/แขน)
(ใหม่)          1-problem           แก้จากรูปใน pack; ห้ามมีสินค้าเรา
(ใหม่)          4-result            แก้จากรูปใน pack; ตอบปัญหาใบ 1 ตรงๆ
```

สิ่งที่เสียไปจากการตัด close-up/wide: ต้องตัดสินใจ (ข้อ 8-Q3)

### 2.1 code: ที่เดียวที่รู้ชื่อไฟล์ (pack_layout.py ใหม่)
```
layout_of(pack)  -> "legacy" | "ba-v1"   (อ่านจาก product.json/post.json field `layout`; ไม่มี = legacy)
image_names(pack), gen_dir(pack) (generated/ vs images/), roles(pack)
```
ไฟล์ที่ hardcode ชื่อ/โฟลเดอร์วันนี้ (ต้องเปลี่ยนมาเรียก resolver): prepare_assets, qa_assemble, gen_images, pre_qa, room_check,
drive_sync, flow_prep, review_sheet, auto_gen, video_flow, video_ingest, video_prompt, pipeline.py (บรรทัด ~801), brief.py
(fb_post อ่านจาก post.json image_paths อยู่แล้ว + fallback glob annotated/ -> ใช้ได้เกือบเลย)

## 3. รายการเปลี่ยน: อะไรพังได้ / ทดสอบยังไง

### P0 pack_layout resolver (ไม่เปลี่ยน behavior)
- ทำ: resolver + ให้ 14 ไฟล์ข้างบนเรียกแทน constant; default = legacy
- พังได้: import วน (qa_assemble/prepare_assets/pre_qa มี IMAGE_NAMES ของตัวเอง 4 ที่ ซ้ำกัน) ; pack legacy หาไฟล์ไม่เจอ
- เทส: 613 tests ต้องผ่านโดยไม่แก้ test; เพิ่ม golden test: legacy pack fixture -> output ของ drive_sync(dry-run)/fb_post(dry-run)/review_sheet เหมือนก่อนแก้ทุก byte

### P1 brief v2 + gen 2 wave (brief.py, gen_images.py, stage_rules.py, rules/image.md)
- ทำ: brief.json (layout ba-v1): `shots.problem / product / in_use / result`, `edit_base` (รูปที่ใช้แก้: in_use หรือ product), `changes.problem` / `changes.result` (บอกเฉพาะสิ่งที่เปลี่ยน), render-brief สร้าง 2 ชนิด prompt: gen-from-ref (2,3) และ edit-from-image (1,4: "Edit the attached scene reference ... Keep EXACTLY the same room/window/props/camera/light. Change only: ...")
- gen_images: แยก 2 wave (wave 2 รอไฟล์ wave 1 ผ่าน pre-QA), แนบรูป wave 1 เป็น -i, timeout/retry แยกตามชนิด (edit >= 900s, เดิม 120s ตัดทุกงาน edit)
- พังได้: (a) timeout เดิม 120s kill งาน edit ทุกรูป (b) `-o codex-last-message.txt` ชน เมื่อรันหลาย call ใน generated เดียว (c) validate เดิมบังคับ shots.hero/close_up/wide_angle/context + "context ต้องมี hand" -> ต้องแยก validator ตาม layout (d) parse_final_prompts ผูกกับ heading ชื่อไฟล์ 01-04 (e) ใช้เวลา gen นานขึ้น 2 เท่า (2 wave) กับ auto-prepare 19:35
- เทส: unit test render-brief ทั้ง 2 layout (legacy snapshot ต้องเท่าเดิม); gen_images ด้วย fake runner ตรวจลำดับ wave + argv แนบรูปถูก + timeout ต่อชนิด; ทดสอบจริง 1 pack (ใช้ไม้ถูพื้น/ที่ลับมีดเป็น regression: ได้ภาพใกล้ pilot)
- ตัวเลขที่ต้องวัดก่อนตั้ง SLA auto-prepare: เวลาจริงต่อ wave (log จาก pilot: ยังไม่มีตัวเลข รวบรวมจาก run_log)

### P2 pre-QA / room-check รู้ role (pre_qa.py, room_check.py, qa_assemble.py)
- ทำ: (a) room_check: 1-problem ยอมสว่าง/สีต่างจาก plate ตาม threshold แยก (เคสม่านม้วนที่ติด flag โดยตั้งใจ) (b) เช็ค scene-lock ใบ 1 vs 4: กรอบกล้อง/ตำแหน่งหน้าต่าง/ของประกอบตรงกัน (edge-structure คล้าย + ถ้าต่ำให้ flag; เคส roller-blind: ใบ 4 ถอยกว้างกว่าใบ 1) (c) composition ชุดใหม่: product อยู่กลางใบ 2, problem ต้อง "ไม่มีสินค้า" (เช็คด้วยตา; script บอกไม่ได้) (d) safe-zone มือถือ (ข้อ 6.2)
- พังได้: threshold เดิมจะ flag problem ทุกชุด (false positive จนคนเลิกเชื่อ) หรือถ้าผ่อนเกินจะไม่จับ legacy ที่ผิดจริง -> threshold แยกตาม role/layout เท่านั้น ไม่แตะค่า legacy
- เทส: test ใช้รูปจริงจาก packs-ba (4 ชุดผ่าน; roller-blind v1 ใบ 4 ถอยกว้างต้อง flag ถ้าตั้งเกณฑ์ถูก) + รูป legacy ใน tests/fixtures ต้องได้ผลเท่าเดิม
- pre_qa เช็คโลโก้ไม่ได้ (รู้อยู่แล้ว) -> visual QA โดยตายังบังคับ (rules/qa-package.md เพิ่มข้อ: เฟรมแรก=ปัญหา ไม่มีสินค้าเรา, ใบ 4 ตอบใบ 1, ฉากเดียวกัน)

### P3 callout story (overlay.py, qa_assemble.py, skill stp-qa-review, post.json)
- ทำ: callouts เป็น "สคริปต์ 4 บรรทัด" ใน post.json (key = role ไม่ใช่ชื่อไฟล์) + `callout-lint` (0 token):
```
- ครบ 4 ใบ ใบละ 1 ข้อความ <= 2 บรรทัด (ความยาว/บรรทัดตั้งจาก v4: <= ~16 ตัวอักษรไทย)
- ใบ 2 ขึ้นต้น "เลย..." (ตัวเชื่อมเรื่อง) ; ใบ 1 = ปัญหา ; ใบ 4 = ผลที่เห็นในรูปเท่านั้น
- คำต้องห้าม (config/callout_words.json): คำเขียน/ทางการ (อ่างโล่ง, ขึ้นชั้น, ...) + overclaim (เย็นลง, ดีที่สุด, 100%...) เติมได้
- ตำแหน่ง: ต้องอยู่ใน safe-zone และห้ามทับตัวสินค้า/โลโก้ (กฎเดิม QA)
```
- พังได้: qa_assemble ตรวจ `set(callouts) == set(IMAGE_NAMES)` และ expected_paths -> ต้องผ่าน resolver; overlay.py map ตาม key ชื่อไฟล์; post.json legacy มี image_callouts key 01-hero..; list คำต้องห้ามกว้างเกิน = ปฏิเสธข้อความดี
- เทส: ป้อน callout v4 ของ pilot 4 ชุด ต้องผ่าน lint ทั้งหมด; ป้อน v2 ที่ STP ตีกลับ (คำเขียน) ต้องไม่ผ่าน; overlay golden image สำหรับ legacy ต้องเหมือนเดิม

### P4 caption v9 (caption_lint.py, rules/caption.md, caption-hooks.md, skill stp-affiliate-caption)
- ทำ: lint mode `ba` (เลือกจาก layout):
```
บรรทัดแรก = hook ปัญหา (ตรงกับใบ 1) | ย่อหน้า 2 ขึ้นต้น "เลยลองดู" + "ตัวนี้" | บรรทัด "...เดิม ... แต่ ..." (ของเดิม ห้องเดิม)
CTA ท้าย | เว้นบรรทัด | hashtag 3-6 (มี #STPPicks #ShopeeAffiliate) | พิกัดสินค้า: <link>   (ลำดับตามที่ pilot ใช้อยู่)
ความยาว ~265-315 ตัวอักษร (ตั้งเป็น warning ไม่ใช่ error ก่อน) | emoji = 0 | ไม่มี bullet / "✨ จุดเด่น" | ไม่อ้าง "รูปแรก/รูปสุดท้าย"
```
- reel-caption: สร้างเฉพาะ Reel pick, สั้นกว่า + ลิงก์ -V; shopee-caption: CAPTION / SEARCH / LINK ทุก pack (สร้างจาก template ใน script, ไม่ใช้ token)
- พังได้: (a) lint เดิมให้ emoji <= 2 และมี "BODY_TOO_THIN" กับ hook-type classifier (8 แบบ) -> v9 hook ขึ้น "other" ทำ A/B report เพี้ยน (b) `fb_post.reel_caption` ทำ caption.replace(photo_link, vlink) และ `drive_sync.short_reel_caption` สร้างเอง -> ถ้ามี reel-caption.txt ใน pack ต้องให้ไฟล์นั้นชนะ + ยัง fail closed เมื่อ -V ไม่ถูก (c) `reel_watch.shopee_text/_pack_caption` สร้าง shopee-caption เอง -> จะทับไฟล์ที่เขียนไว้
- เทส: lint test ด้วย caption v9 ของ 4 pack (ผ่านหมด) + caption legacy เดิม (ผ่านเหมือนเดิม) + caption มี emoji/bullet ใน ba (ต้องตก); pack ที่ไม่ใช่ Reel pick ผ่านได้โดยไม่มี -V; test fb_post.reel dry-run เลือก reel-caption.txt และ block ถ้าลิงก์ไม่ใช่ -V
- ตัดสินใจ A/B: ดู Q4

### P5 Reel prompt + preflight (video_prompt.py, video_flow.py, video_ingest.py, rules/video.md, videos/UNIVERSAL_VIDEO_PROMPT.md)
- ทำ: variant `before-after-v1` สร้างจาก brief (`action_direction`, start/end) ตาม RULE-PROPOSAL: Start/End frame (แบบ A) + แบบ 4 รูป (B); ใช้ images/ เท่านั้น (ห้าม annotated/ ห้าม work/); เปลี่ยนข้อความ rules/video.md จาก "ห้ามแก้ Universal prompt" เป็น "Universal = legacy; before-after-v1 = ชุด problem/result"
- preflight (script): ใบแรก=problem, ใบท้าย=result, ไม่ใช่ annotated, กรอบ 1 vs 4 ต่างกันเกินเกณฑ์ -> เตือนให้สั่ง pull-back ใน prompt, motion เสี่ยง (มีด/ตะกร้าปั่น/ของเหลว) -> แนะนำ hard-cut
- พังได้: VARIANT A ของ legacy (Universal verbatim) ต้องไม่เปลี่ยนตัวอักษร (test_video_prompt/test_video_flow); video_ingest พิมพ์ลำดับอัปโหลด 01-hero.. ตายตัว
- เทส: snapshot Universal ของ legacy; ba prompt ของ roller-blind ต้องมี "DOWNWARD", "exact first frame", ไม่มี "Do not demonstrate functionality"

### P6 fb_post / drive_sync / lifecycle / dashboard
- fb_post: อ่านรูปจาก post.json image_paths -> ใช้ได้ทันทีถ้า post.json ba มี `image_paths` (ตอนนี้ packs-ba/post.json มีแค่ image_callouts ต้องเติม); ต้องเช็คเพิ่ม: ไม่ส่งรูปจาก images/ (text-free) โดยบังเอิญ; pack ใหม่ผ่าน QA อยู่ ready-to-post แล้ว mark-scheduled จึงย้ายไป scheduled; record_scheduled/fb_scheduled_prev ใช้แบบเดิม
- drive_sync: `generated/` + IMAGE_NAMES -> resolver; ส่ง 4 รูป text-free จาก `images/`; text_files ส่ง prompt.txt จาก reel-prompt.md (ไม่ใช่ master_prompt เดิม) + reel-caption + shopee-caption
- lifecycle/archive_pack/pack_status/doctor/dashboard_sync: เช็คว่าใครอ้างโฟลเดอร์ generated/ หรือชื่อไฟล์ (grep ตอนทำ) ; dashboard ควรมีคอลัมน์ layout
- พังได้: drive-sync pack legacy ที่อยู่บน Drive แล้ว (_done/) ; token Drive หมดอายุ ~7 วัน (ไม่เกี่ยว layout แต่ทดสอบจริงไม่ผ่านถ้า expired)
- เทส: test_fb_post / test_drive_sync เพิ่ม fixture ba (rclone fake runner) ; dry-run บน packs-ba จริง 4 pack: รูป 4 ใบ ลำดับถูก, ไม่มี annotated ใน Drive, ข้อความครบ

### P7 rules + skills + auto_gen
- rules/image.md, qa-package.md, caption.md, caption-hooks.md, video.md, core.md (Standard: before/after) ; `.claude/skills/stp-image-brief`, `stp-qa-review`, `stp-affiliate-caption`, `batch-prep` ; `scripts/auto_gen.py` prompt ของ claude -p (อ้างชื่อ 01-hero, regen.json key) ; `stage_rules.brief_context`
- พังได้: auto_gen เปิด `claude -p` 19:35 ด้วย prompt ที่อ้าง 4 role เดิม -> ถ้าลืมแก้จะ gen ชุดเก่าเงียบๆ หลังเปิด layout ใหม่ -> ให้ layout เป็น "ค่าเริ่มต้นต่อ pack" ที่ prepare ตั้ง ไม่ใช่ global switch
- เทส: test_stage_rules/test_auto_gen ; dry-run `auto-prepare` 1 วัน (ไม่ตั้งเวลา)

## 4. Backward compatibility (pack ที่ตั้งเวลาแล้ว)

```
หลักการ  - field `layout` อยู่ใน pack: ไม่มี = legacy ; pack legacy ผ่านโค้ดทุกจุดเหมือนเดิม
         - ไม่ migrate pack เก่าอัตโนมัติ ไม่แก้ output/scheduled เอง
         - flag global ไม่มี (กันสลับแล้วของพังกลางทาง)
         - pack ใหม่ที่ prepare หลังเปิดใช้ = ba-v1 ; STP สั่งเท่านั้นถึงจะเปิด
เทส      - golden snapshot ของ legacy ทุก stage (ข้อ P0) ก่อนแตะโค้ดอะไรก็ตาม
         - รัน `pipeline.py status` / `queue` / `doctor` บน repo จริงก่อน-หลัง ต้องไม่ต่างในส่วน legacy
         - 613 tests ผ่านทุก phase (กฎ: แก้ test ที่ล้มก่อน push)
```

## 5. ลำดับทำ + ขนาด

```
P0 resolver (no behavior)     -> P1 brief+gen 2 wave -> P2 QA -> P3 callout -> P4 caption -> P5 reel -> P6 fb/drive -> P7 rules/skills
เสี่ยงต่ำ ทำก่อน              ใหญ่สุด/ต้องทดสอบจริง   เกณฑ์ต้องวัด    ทำขนานกับ P4 ได้
ทุก phase = 1 branch + 1 PR, commit แบบ conventional แยกกลุ่ม (feat/refactor/test/docs), ไม่ push จนกว่า STP สั่ง
```
- P3/P4/P5 อิสระต่อกัน ทำขนานได้หลัง P0; P1 กับ P2 ควรไปด้วยกัน (gen wave ต้องมี QA wave 1)
- ก่อนเริ่ม P1: วัดเวลา gen จริง + ตั้ง timeout (ข้อมูลจาก pilot ยังไม่ได้เก็บเป็นตัวเลข)

## 6. Open points ที่ STP ถาม

### 6.1 Flow credits (2 account สลับ ~2 gen/วัน; วิดีโอ 1 สินค้า/วัน)
ข้อมูล: 50 credits/วัน/account reset 22:00, ~30/คลิป -> 1 gen/account/วัน (เครดิตเหลือ ~20) ; STP มี 2 account สลับ (16 ธ.ค.) = ~2 gen/วัน รวม ; โพสต์ Reel/Shopee Video เลือกวันละ 1 สินค้า (STP) -> gen ที่ 2 ใช้เป็น retry ได้ ; roller-blind รอบแรกพลาดทิศเคยเสียทั้งวัน (ก่อนมี account ที่ 2)
ยืนยันแล้ว (STP 16 ธ.ค.): 30 credits/คลิป ที่ 10 วินาที, 720p, 9:16 เท่ากันทั้ง 2 account ; ยังไม่ได้ยืนยันเวลารีเซ็ตของ account ที่ 2 (ถือว่า 22:00 เหมือนกัน จนกว่า STP บอกต่าง)

ค่า Flow ตายตัว (ใส่ใน prompt.txt/PHONE.txt ของทุก pack ต่อจากนี้): 9:16 | 10 วินาที | 720p | output 1 | gen 1 ครั้งต่อกด (~30 credits) ; ห้ามขึ้นความละเอียด/ความยาว (ราคาเพิ่ม)

```
ทางเลือก                                   ผล
A Start/End frame (1-problem -> 4-result)   ล็อกปลายทาง ทิศผิดยาก (แนะนำ ใช้ก่อน)
B 4 รูป ingredients                         ใช้เมื่อไม่มีโหมด A ; เสี่ยงทิศ ต้องมีข้อความทิศใน prompt
C hard-cut 4 ช็อต (ไม่โชว์ motion)          สำหรับของเสี่ยง (มีดผ่านช่อง, ตะกร้าปั่น, ของเหลว)
D โมเดลถูกกว่า/Fast ถ้า Flow ยังเปิดโหมดเฟรมแรก-ท้าย    ได้ regen เพิ่ม ถ้าราคาลดจริง (ต้องดูราคาบนปุ่ม)
```
กติกาเสนอ: gen หลัง 22:05 (credits รีเซ็ต) ของ pack ที่จะโพสต์ Reel; preflight ผ่านก่อนกด; ครั้งที่ 1 ผ่าน G7 = จบ (ไม่ gen เพิ่ม); ไม่ผ่าน = ส่งภาพ/คลิปให้ดูก่อน แล้ว retry 1 ครั้งด้วย account ที่ 2 โดยแก้ prompt/โหมด (A->B หรือ hard-cut, ตัดประโยคเสี่ยง) ห้ามใช้ prompt เดิมซ้ำ; ไม่ผ่านทั้ง 2 ครั้ง = ข้าม Reel วันนั้น (ไม่กระทบโพสต์รูป) ; คลิปเดียวใช้ทั้ง FB Reel + Shopee Video ; อย่าเอา gen ที่ 2 ไปทำสินค้าอื่นถ้ายังไม่ผ่านของวันนั้น (Reel วันละ 1 สินค้า)
เลือก pack ที่ได้คลิปด้วย `video-pick` (VSS) + เงื่อนไขใหม่ "motion ปลอดภัย / ทิศชัด" (ไฟเปิด/ม่านลง/ของขึ้นชั้น = ดี)

### 6.2 feed มือถือตัดรูป 3-4
```
ยังไม่รู้ขนาดตัดจริง -> Step 0 (ไม่ใช้ code): STP แคปหน้า feed บนมือถือของ 4 โพสต์ pilot ให้ผม วัดแล้วกำหนด safe-zone จากของจริง
สมมติฐานชั่วคราว: ใบ 2-4 โดนตัดบน/ล่างเป็นแถบ -> วัตถุหลัก + callout + "ผลลัพธ์" ต้องอยู่แถบกลาง (~60% ของความสูง)
มาตรการ (ใช้รวมกันได้):
 1) composition rule ใน brief: result/product อยู่กลางภาพ callout ไม่อยู่ขอบบน/ล่างสุด
 2) pre_qa จำลอง crop (แถบกลาง) -> เช็ค centroid ของวัตถุ + กล่อง callout อยู่ในแถบ
 3) Reel/รูปใบ 1 (ขนาดเต็ม) เป็นตัวเล่า "ปัญหา" ; ใบ 4 อ่านออกแม้ถูกตัด
 4) (ถ้ายังไม่พอ) สลับลำดับโพสต์: ให้ result เป็นใบที่ 2 แทน 4 -> แลกกับการเล่าเรื่องเรียง (ต้องให้ STP ตัดสิน)
```
พังได้: เกณฑ์ผิด -> flag ทุกใบ; ทดสอบ: รัน crop-sim กับ 16 รูปของ pilot เทียบกับสิ่งที่ STP เห็นบนมือถือจริง

### 6.3 role เดิม vs ใหม่ -> ข้อ 2 (ตัด close-up/wide ออกจากโพสต์; scale/คุณภาพต้องไปอยู่ callout/caption)
### 6.4 backward compat -> ข้อ 4

## 7. แปลงโพสต์ที่ตั้งเวลาไว้แล้ว (18-20 ธ.ค.) เป็น before/after

อ่านจาก `output/scheduled` (read-only) 16 ธ.ค. 10:30

```
slot             pack              ใน FB แล้ว   A/B  -V   รูป/caption ตอนนี้
18 ธ.ค. 12:00    curtain-rod       photos       A    มี   4 รูปเก่า + caption มี ✨/bullet
18 ธ.ค. 19:30    solar-light       photos       B    ไม่มี  เหมือนกัน
19 ธ.ค. 12:00    led-star-curtain  photos       A    มี   เหมือนกัน (Reel pick เดิม)
19 ธ.ค. 19:30    makeup-bag        photos       A    ไม่มี  เหมือนกัน
20 ธ.ค. 12:00    water-bottle      photos       B    มี   เหมือนกัน (Reel pick เดิม)
20 ธ.ค. 19:30    dog-toy           photos       A    ไม่มี  เหมือนกัน
(16-17 ธ.ค. = pilot 4 ชุด STP จัดการแล้ว; ยังไม่มี Reel ตั้งไว้ของ 18-20 -> ไม่ต้องลบคลิปเก่า)
```
ข้อสังเกต: ทั้ง 6 caption เดิมใช้ ✨ + bullet ("✨ จุดเด่น •...") = ผิดมาตรฐาน v9 ต้องเขียนใหม่ทั้งหมด; 19 ธ.ค. เป็น A ทั้งคู่ (กฎ A/B วันละ 1+1 -> เช็คก่อนตั้งใหม่)

### 7.1 ต่อ pack: ต้องทำอะไร (ไอเดียเบื้องต้น ผมดูรูปจริงก่อน gen ทุกใบ)

| pack | problem (ใบ 1) | result (ใบ 4) | ใช้ของเดิมได้ | ความเสี่ยง |
|---|---|---|---|---|
| curtain-rod | หน้าต่างเดิม ผ้าม่านห้อยหย่อน/แขวนชั่วคราว ไม่มีราวสินค้า (สื่อ "อยากเปลี่ยนราว ไม่อยากเจาะ") | ราวตึง ผ้าม่านเรียบ (ใกล้ 01-hero) | product=01-hero, in-use=04-context (มือเลื่อนม่าน), result แก้จาก hero | กรอบหน้าต่างน้ำตาลเข้ม + ผ้าม่านดอก ต้องตรงทุกใบ (brief เดิมล็อกไว้); ห้ามอ้างรับน้ำหนักเกินที่ listing ระบุ |
| solar-light | ทางเดินสวนมืด มือถือส่องไฟมือ (ไม่มีไฟสินค้า) | ไฟเรียงริมทางเรืองอุ่น (hero) | hero = result ได้เลย; in-use=04-context (มือปักดิน) | ฉากพลบค่ำ: room-check/exposure ต่างกันมาก ต้องใช้เกณฑ์ night แยก; ห้ามเกินจริงว่าส่องสว่างทั้งสวน |
| led-star-curtain | หน้าต่างเดิม ห้องตอนค่ำ ไม่มีไฟ ดูเฉยๆ | ไฟดาวเปิดอุ่นทั้งหน้าต่าง (hero) | hero = result; in-use=04-context (มือกดรีโมต) | ง่ายสุด (แก้เป็น "ปิดไฟ" จาก hero); เหมาะทำ Reel (ไฟเปิด = ทิศชัด) |
| makeup-bag | เครื่องสำอาง/แปรงกองกระจายบนโต๊ะ ไม่มีกระเป๋า | กระเป๋าเปิด ช่องเรียบร้อย (hero) | hero = result; in-use=04-context (มือดึงแปรง) | จำนวน/ชนิดของเครื่องสำอางต้องชุดเดียวกันทั้ง 4 ใบ; ห้ามโลโก้แบรนด์เครื่องสำอาง |
| water-bottle | โต๊ะทำงาน แก้วเล็กว่าง ไม่มีกระบอก | กระบอก 4L เต็มข้างแก้วน้ำ (hero) | hero = result; in-use=04-context (มือยกกระบอก) | ห้ามอ้างสุขภาพ/"ดื่มน้ำพอ"; ฉลากกระบอกต้องไม่เพี้ยน |
| dog-toy | เศษของเล่นเก่าที่โดนกัด (ไม่มีลูกบอลสินค้า) บนสนามหญ้า | ลูกบอลส้มสภาพเต็ม + หมาตัวเดิมคาบ (04-context) | in-use=04-context; product=hero | หมาต้องตัวเดิมทุกใบ (ยาก); ห้ามอ้าง "ไม่พัง/ทน" (ไม่มีหลักฐาน) ใบ 4 โชว์แค่ลูกบอลสภาพดี |

ต้องทำต่อ pack (เหมือนกันทุกตัว):
```
1. brief v2 (problem/result/edit_base/changes)       Opus   (ดู ref-512 + รูปเดิมใน pack)
2. gen 1-problem + 4-result (แก้จากรูปเดิมใน pack)    codex edit mode, background, timeout >= 900s ; ใบ 2-3 reuse จาก generated/ เดิมที่ผ่าน QA แล้ว
3. QA ตา + pre_qa   scene-lock 1 vs 4, ไม่มีสินค้าในใบ 1, ไม่มีโลโก้/ตัวหนังสือปลอม
4. callout 4 ใบ (script story + lint)              Sonnet
5. caption v9 + reel-caption + shopee-caption       Sonnet
6. ส่ง preview ให้ STP ดูทีเดียว (review sheet)
7. สำเนาไปอยู่ output/packs-ba/<pack>/ (copy only ไม่แตะ scheduled/) จนกว่า STP OK
8. Reel เฉพาะที่ได้ slot (ข้อ 7.3): reel-prompt + -V ครบ
```
-V link: ต้องมีก่อนทำ Reel เท่านั้น (curtain-rod, led, bottle มีแล้ว; solar/makeup/dog-toy ไม่มี)

### 7.2 ลำดับ + เวลา (BKK) เพราะโพสต์ตั้งไว้ใน FB แล้ว

หลักคิด: เรียงตามเวลาโพสต์; เสร็จ + STP OK อย่างน้อย ~12 ชม. ก่อนเวลาโพสต์ (เผื่อ regen 1 รอบ)

```
อ. 16 ธ.ค. (วันนี้)  - STP OK แผนนี้ + เลือกคำตอบข้อ 8
                     - ผมทำ brief v2 + gen ใบ 1/4 ของ curtain-rod, solar-light (+ led ถ้าเวลาพอ)
พ. 17 ธ.ค. เช้า      - preview ชุด 18 ธ.ค. (curtain-rod, solar) + callout + caption v9 -> STP ดู/แก้
พ. 17 ธ.ค. บ่าย-เย็น - STP OK -> STP สลับรูป/caption ใน Business Suite ของ 2 โพสต์ (ต้องเสร็จก่อน 18 ธ.ค. 12:00; แนะนำก่อน 17 ธ.ค. 19:30)
                     - ผม gen + QA ชุด 19 ธ.ค. (led, makeup)
พฤ. 18 ธ.ค. เช้า      - preview ชุด 19 ธ.ค. -> STP OK -> สลับก่อน 18 ธ.ค. 19:30 (เผื่อก่อน 19 ธ.ค. 12:00 ~15 ชม.)
                     - gen + QA ชุด 20 ธ.ค. (bottle, dog-toy)
ศ. 19 ธ.ค. เช้า      - preview ชุด 20 ธ.ค. -> STP สลับก่อน 19 ธ.ค. 19:30 (dog-toy ยากสุด เผื่อเวลามากสุด -> เริ่มทำ 18 ธ.ค. ได้)
```
ถ้า gen ช้ากว่าแผน: โพสต์ใดไม่ทัน = ปล่อยเป็นแบบเดิมวันนั้น (ไม่รีบสลับของไม่ผ่าน QA) แล้วย้าย before/after ไปโพสต์รอบถัดไป

กลไกสลับบน FB (ต้อง STP ตัดสิน/ทำเอง ตามกฎ production):
```
a) STP แก้โพสต์ที่ตั้งเวลาใน Business Suite เอง (รูป + caption) เหมือน 16 ธ.ค.   <- แนะนำ ไม่มีการลบ ไม่มีโพสต์ซ้ำ
b) ลบ + ตั้งใหม่ด้วย fb_post (ต้อง STP สั่งลบทีละโพสต์ ชัดเจน)                   <- เสี่ยง/ย้อนไม่ได้
หลังสลับ: ตรวจ ป้าย AI (ตั้งผ่าน API ตอนสร้าง ถ้าแก้มือต้องใส่เอง), ตะกร้า Shopee, ลิงก์ A/B ตรง product.json ;
อัป post.json (fb_scheduled_prev + ที่ id ใหม่ถ้ามี) เพื่อ record ให้ตรงของจริง
```

### 7.3 Reel (วันละ 1 สินค้า; gen ได้ ~2 ครั้ง/วันจาก 2 account) กับ 18-20 ธ.ค.
```
หน้าต่าง credits (reset 22:00)      คลิป                         โพสต์ Reel
16 ธ.ค. 22:00 -> 17 ธ.ค. 22:00      wall-shelf (ค้างจาก pilot)    17 ธ.ค. 20:30   (STP ตัดสินเรื่อง roller-blind คืนนี้ก่อน)
17 ธ.ค. 22:00 -> 18 ธ.ค. 22:00      led-star-curtain  (A mode)   19 ธ.ค. 20:30   (Reel pick เดิม -V มี)
18 ธ.ค. 22:00 -> 19 ธ.ค. 22:00      water-bottle                 20 ธ.ค. 20:30   (-V มี)
สำรอง: gen ที่ 2 ของแต่ละวัน (account 2) = retry ของคลิปวันนั้น หรือเตรียมคลิปวันถัดไปล่วงหน้าเมื่อคลิปแรกผ่านแล้ว ; ที่ลับมีด + ไม้ถูพื้น: ไม่ทำ Reel (STP: วันละ 1 สินค้า, ย้าย _done แล้ว) ; Reel 18 ธ.ค. (curtain-rod): ทำได้ถ้า STP ต้องการ เพราะมี gen เผื่อแล้ว แต่ยังต้องเป็น 1 สินค้า/วัน
```
หมายเหตุ: wall-shelf 17 ธ.ค. ยังเป็นคลิปเก่าในคิว (HANDOFF packs-ba) ต้องให้ STP ตัดสินแยก; ตารางข้างบนเป็นข้อเสนอ ไม่ได้ตั้งอะไร

### 7.4 ทำก่อนมี code หรือรอ code?
```
A ทำมือตามวิธี pilot (แนะนำ)  ไม่ต้องรอ P0-P7; ผมรัน gen_images.run_codex edit mode + lint ด้วยมือ; ได้ทัน 18-20 ธ.ค.; ผลที่ได้ใช้เป็นข้อมูลวัด timeout/ปัญหาจริงก่อนเขียน code
B รอ code ครบก่อน            สะอาด แต่ 18 ธ.ค. ไม่ทัน
```
คำเตือน: pack ที่แปลงมือจะอยู่ใน packs-ba (layout ba-v1) จนกว่า P6 เสร็จ -> fb_post/drive_sync ยังอ่านไม่ได้ => STP สลับ FB เอง + ผมส่งรูป/caption ให้ผ่าน output/packs-ba (Drive sync ใช้มือ/rclone เองตามที่ทำกับ pilot)

## 8. ต้องให้ STP ตัดสิน (พร้อมคำแนะนำ)

```
Q1 ชุดรูปโพสต์ = 4 ใบ problem/product/in-use/result (ตัด close-up/wide)?          แนะนำ: ใช่ (ตามที่ STP อนุมัติ pilot)
Q2 pack ใหม่อยู่ที่ไหน: ให้ pipeline สร้างใน output/ready-to-post (layout ba-v1) หลัง QA; ย้ายไป output/scheduled เมื่อตั้งเวลาแล้ว; packs-ba เก็บเป็น pilot/fixture
   หรือ packs-ba เป็นที่ทำงานต่อไป?
Q3 scale/คุณภาพที่เสียจากตัด wide/close-up: ย้ายไป callout ใบ 2-3 + caption (ขนาดจาก listing)?   แนะนำ: ใช่ ; ดูผลจาก pilot ก่อนปรับ
Q4 A/B: v9 ทุกตัวขึ้นต้นด้วยปัญหา -> A/B เดิม (hook type) ไม่ต่างกันแล้ว  แนะนำ: ติด tag layout ใน analytics (ba vs legacy) + A/B ต่อด้วยรูปแบบ hook (moment/question/wish_but) ที่ยังเป็น "ปัญหา" ; เพิ่ม hook type ใหม่ "problem" ใน caption_lint
Q5 วัดผล: pilot 4 ชุด = ชุดวัด; ถ้าแปลงทั้ง 6 ที่เหลือ จะไม่เหลือโพสต์ legacy ช่วงนั้นเป็น control (ใช้ย้อนหลัง 50 โพสต์แทน; reach 20-60 views = สัญญาณเบา)   แนะนำ: แปลงทั้งหมดตามที่ STP ต้องการ + เก็บ tag layout ไว้เทียบ
Q6 ทำมือ 18-20 ธ.ค. ก่อน (7.4 A) ใช่ไหม  แนะนำ: ใช่
Q7 Reel คืนนี้/17 ธ.ค./19-20 ธ.ค. ตามตาราง 7.3 ?   (ต้องการคำตอบเรื่อง roller-blind เก่า + wall-shelf เก่าก่อน)
```


### 8.1 คำตอบ STP (16 ธ.ค. 11:21) + ผลต่อแผน
```
Q1 ใช่ (4 ใบ ตัด close-up/wide)        Q2 ใช่ (pack ใหม่ใช้ lifecycle ปกติ: ready-to-post -> scheduled หลังตั้งเวลา)     Q3 ใช่ (scale/คุณภาพ -> callout 2-3 + caption)
Q4 ถามกลับ: A/B hook ยังต้องแยกไหม? STP ชอบแบบ pilot แต่บางคำดูแปลก
   -> ข้อเสนอ: เลิก A/B ตาม hook; ใช้ v9 เป็นแบบเดียว; ที่แก้คือ "คำ" -> word list ใน caption-lint/callout-lint (คำเขียน/คำแปลก เติมได้เรื่อยๆ จากที่ STP บอก); field A/B ใน Sub ID คงไว้เป็นแท็กเฉยๆ ไม่ใช้ตัดสิน
Q5 แปลงทั้ง 6 ตัวที่เหลือ
Q6 STP ขอดูผล pilot วันที่ 16 ก่อน (โพสต์ไปแล้ว) ถ้า OK STP จะรื้อ flow
   -> HOLD: ยังไม่ gen ชุด 18 ธ.ค. ; คืนนี้ (ดึก) รีวิวร่วมกัน: ยอดดู/ยอดคลิป/ภาพรวม แล้ววิเคราะห์ด้วยกัน
Q7 roller แก้แล้ว; โพสต์ดึกวันที่ 16 รีวิวอยู่ ยังไม่แก้; วันอื่นๆ ต้องแก้
```
ผลต่อ timeline ข้อ 7.2: gen ชุด 18 ธ.ค. เลื่อนจาก "วันนี้" เป็น "หลังรีวิวคืนนี้" -> ถ้า OK เริ่ม 17 ธ.ค. เช้า (ต้อง STP สลับ 18 ธ.ค. 12:00 ภายใน 17 ธ.ค. 21:00 ตึงขึ้น: แนะนำให้รีวิวคืนนี้เสร็จพร้อมสั่งเริ่มทันที ; ถ้าไม่ทัน ชุด 18 ธ.ค. โพสต์แบบเดิม)


อัปเดต (STP 11:22): 16-17 ธ.ค. ขึ้นชุดนำร่องครบแล้ว เหลือแค่ Reel (roller-blind 16 ธ.ค. 22:00 และ wall-shelf 17 ธ.ค. 22:00 = คลิปเก่า/ยังไม่ได้เปลี่ยน) -> งานแปลงเหลือเฉพาะ 18-20 ธ.ค. (6 โพสต์) + Reel ของ 16-17

### 8.2 ข้อมูลสำหรับรีวิวคืนนี้ (เตรียมไว้ล่วงหน้า)
```
ที่มีแล้ว  : FB insights (data/fb_insights.json อัปเดต 16 ธ.ค. 01:00) = ยอดดู/reach ต่อโพสต์
ที่ยังขาด : Shopee click/conversion report หลัง 9 ธ.ค. (ไฟล์ล่าสุดใน click-reports/ = 3-9 ธ.ค.) -> STP export ใหม่ (Click + Conversion) ก่อนรีวิว
เปรียบเทียบ: pilot 4 ชุด (ที่ลับมีด/ม่านม้วน 16 ธ.ค.; ไม้ถูพื้น/ชั้นห้องน้ำ 17 ธ.ค.) vs โพสต์ย้อนหลัง; n เล็ก reach 20-60 ดู = สัญญาณเบา ไม่ใช่ข้อสรุป
ข้อจำกัด  : โพสต์ 16 ธ.ค. เพิ่งขึ้น (12:00 ที่ลับมีด / 21:00 ม่านม้วน) ยอดช่วงดึกยังน้อย -> ดูเทรนด์ ไม่ตัดสินจากยอดดิบ
```

## 9. Out of scope (ไม่ทำใน plan นี้)
ไม่แก้ code / ไม่แตะ FB / ไม่ลบ/ย้าย output/scheduled / ไม่ commit / ไม่ลบ `*.bak-pre-v9` ใน packs-ba / ไม่แก้ plans/video-pipeline-draft.md

## 10. งบ token (เพิ่มตามที่ STP ท้วง: flow เดิมลด token อยู่แล้ว แผนใหม่ต้องไม่ทำให้แพงขึ้น)

หลักเดิมที่ต้องคงไว้ (CLAUDE.md/rules): 1 session ต่อ 1 batch/stage ไม่ resume; Sonnet งานประจำ; `claude -p` ใหม่ 1 ครั้งต่อ stage (caption+brief, QA+callout) ใน auto_gen; gen/pre_qa/lint = script; batch ทุก pack ต่อ stage; โหลดกฎ stage เดียวด้วย `pipeline.py rules <stage>`

ที่แผนก่อนหน้านี้ทำให้ token เพิ่ม (ต้องแก้) และวิธีคุม:
```
จุด                            เสี่ยงเพิ่ม token                      วิธีคุม
brief v2 (Opus)                Opus ต่อ pack                          Sonnet ก่อน ใช้ template ให้เติมแค่ problem/result/changes จาก hook+ref ;
                                                                      Opus เฉพาะเมื่อ G1 ตก 2 รอบ
image QA (G3)                  AI ดูรูปทีละใบ x4 + wave 1 + wave 2    wave 1 (G2) ใช้ script ล้วน ไม่เรียก AI ; หลัง wave 2 AI ดู "sheet รวม 4 ใบ" 1 call
                                                                      (combined_preview เดิม) ; เปิดรายใบเฉพาะที่ script flag ; ไม่ดู 8 ภาพ
regen                          วน gen/QA ซ้ำ                          เพดาน 2 รอบ/ชุด ; รัน QA ซ้ำเฉพาะใบที่ regen ; script ตรวจก่อนเรียก AI ทุกครั้ง
callout (9-10)                 เรียก AI 2-3 รอบ (เขียน/ตรวจ/อ่านเป็นเรื่อง)  เรียก AI ครั้งเดียวต่อ pack: เขียน 4 ข้อความ + self-check a-e เป็น JSON ใน call เดียว ;
                                                                      script lint ตรวจต่อ (ล้ม = แก้เฉพาะบรรทัดที่ lint บอก ไม่เขียนใหม่ทั้งหมด)
caption x3 (11)                เขียน 3 ไฟล์ด้วย AI                    AI เขียนเฉพาะ caption v9 ; reel-caption + shopee-caption สร้างจาก template ใน script
reel-prompt                    AI เขียนต่อ pack                       script สร้างจาก brief (start/end/direction) เหมือน video_prompt เดิม
clip QA (19)                   AI ดูคลิป                              ffprobe ก่อน ; ดูแค่ 3 เฟรม (แรก/กลาง/ท้าย) ไม่ดูทั้งคลิป
analysis (22)                  คุยวิเคราะห์ยาว                        code ออกตารางสรุป ; AI/STP คุยบนตาราง ไม่ขนข้อมูลดิบเข้า context
```
กลไก:
- batch ต่อ stage เหมือนเดิม: brief ทุก pack -> (gen script) -> QA+callout ทุก pack -> caption ทุก pack ; ไม่ทำทีละ pack
- ทุก gate ที่ code ตรวจได้ = code ก่อนเสมอ ; AI เรียกเมื่อ code ผ่านแล้วเท่านั้น (กันเสียเปล่าเมื่อรูปตกเกณฑ์วัดได้)
- วัด: `usage_log.py` / `pipeline.py stats` เก็บ token ต่อ stage ; ตั้งงบเทียบ baseline ของ flow เดิมต่อ pack จากข้อมูลจริง (ยังไม่ได้ดึงตัวเลข) ; pilot-style pack แรกของ flow ใหม่ต้องรายงาน token/เวลา เทียบ baseline ก่อน roll ทั้งหมด
- ถ้าเกิน baseline ~30% (เกณฑ์เสนอ ให้ STP ปรับ) ให้กลับมาตัด step ก่อนขยาย
- งานทำมือ pilot (18-20 ธ.ค.) ก็ใช้หลักเดียวกัน (sheet รวม, 1 call/stage, Sonnet)

## 11. ส่วนไหนใช้ code ล้วน / ต้องใช้ AI (สรุปเสนอ 16 ธ.ค.)

```
CODE ล้วน (0 token)
 2 filter รวม ba-fit ข้อที่เช็คจากข้อมูลได้ (ราคา/ยอด/rating/type ซ้ำ/14 วัน/blocklist)   ; ba-fit "เล่าปัญหาเป็นภาพได้ไหม" ต้องคนตัดสิน = ตอน shortlist
 3 shortlist grid + veto + ธง Reel (VSS)           4 links + verify_link          5 validate/render brief (ตรวจรูปแบบ)
 6-7 สั่ง gen + timeout/retry/wave                 8 pre_qa: ขนาด/ภาพเปล่า/exposure/ซ้ำ/room-check/scene-lock 1 vs 4 (โครงภาพ)/crop-sim safe-zone
 10 callout-lint ข้อ a,f: คำเดียวกันทุกใบ, word list, ความยาว, วางในกรอบ  ; overlay วาดลูกศร/ข้อความ (ตำแหน่ง x,y ที่ AI กำหนดมาแล้ว)
 12 caption-lint ba: รูปทรง v9, ความยาว, emoji/bullet, ลิงก์ A/B/-V ตรง, banned phrase
 13 check-pack + qa-report                         14 ส่ง review sheet                     15,17 fb_post/drive-sync
 19 clip QA ส่วน ffprobe (ความยาว/9:16/ขนาด/codec)  22 import click + report แยก layout
 reel-caption / shopee-caption: สร้างจาก template ใน script (ตัด caption v9 + ใส่ -V) ได้ ไม่ต้องใช้ AI เขียนใหม่
 reel-prompt: สร้างจาก brief (start/end/direction) ด้วย template ได้ (ตามที่ video_prompt ทำอยู่)

ต้องใช้ AI (ตัดสินด้วยตา/ภาษา)
 5 เขียน brief v2 (ปัญหา/ผล/changes ต่อสินค้า)       ; ใช้ Opus
 8 ดูรูปจริง: โลโก้, สัดส่วนจริง, ปัญหา "เห็นจริง", ผลตอบปัญหา, ฉากเดียวกัน  ; ใช้ Opus
 9 เขียนข้อความ callout + เลือกตำแหน่ง/เป้าลูกศร       10 อ่านทั้ง 4 ใบเป็นเรื่องเดียว + ลูกศรตรงเป้า/ไม่ทับสินค้า
 11 เขียน caption v9 (hook ตรงปัญหา/ภาษาเพื่อน)       19 ดูคลิป: ทิศ/เฟรมแรก-ท้าย/สินค้าไม่เพี้ยน (หรือ STP)
 22 วิเคราะห์ผลร่วมกับ STP (ตัวเลข code ทำ ข้อสรุปคนทำ)

STP เท่านั้น: paste snippet scrape/links, เลือกเลข shortlist, preview OK, สลับ/ตั้งเวลา FB, ป้าย AI + ตะกร้า, กด Flow, อัป Reel+เพลง, Shopee Video, export click report

ทำให้ AI น้อยลงได้ถ้า STP OK (ยังไม่ทำ):
 - เกณฑ์ "ลูกศรทับสินค้า/โลโก้": ให้ code ตรวจ (หา bbox สินค้าจาก mask/ความต่างของภาพ) ลดงานตา แต่แม่นน้อยกว่า -> ใช้เป็นตัวกรองก่อน AI
 - word list ให้ STP ชี้คำแปลก -> เข้า lint ถาวร (ครั้งเดียวจบ ไม่ต้องให้ AI ตัดสินซ้ำ)
 - ba-fit ให้ field "problem_visual/result_visual" ใน product ตอน shortlist (คน/AI เขียนครั้งเดียว) แล้ว code กรองที่ไม่มี
```

## 12. Reel + Shopee Video ผ่าน Google Drive (มือถือเป็นหลัก) DRAFT

ที่มีแล้ว: drive-sync ส่ง images/ 4 ใบ + prompt + reel-caption + shopee-caption ไป `stp-picks-flow/<pack>/` ; คลิปเสร็จยังอยู่ ~/Desktop/stp-picks (ไม่ sync) ; จบแล้วย้าย `_done/`
ที่ขาด: ทางกลับของคลิป (มือถือ -> Mac QA) และ checklist บนมือถือ

```
Mac  drive-sync -> Drive <pack>/ : images/ 4 + reel-prompt.txt + reel-caption.txt + shopee-caption.txt + PHONE.txt (ใหม่: ขั้นตอน + checklist G7)
 |
มือถือ  เปิด Drive -> copy prompt -> Flow (Start=1-problem End=4-result) -> เซฟคลิปลง <pack>/clip.mp4 (อัปขึ้น Drive)
 |
Mac  (launchd ดู Drive แทน folder Desktop) เจอ clip.mp4 -> ffprobe QA -> ntfy "คลิป <pack> พร้อม/ไม่ผ่านเพราะ..."
 |
มือถือ  โหลด clip.mp4 -> FB: อัป Reel + ใส่เพลง + วาง reel-caption (-V) + ป้าย AI + ตะกร้า
        Shopee app: อัป Shopee Video + ติดสินค้า + วาง shopee-caption
 |
เสร็จ  ย้าย <pack>/ -> _done/ (ทำเองบนมือถือ หรือ ntfy ปุ่ม/Mac ย้ายให้เมื่อเห็นไฟล์ posted.txt)
```
ทางเลือก
```
A Drive เป็น hub (แนะนำ)  ทุกอย่างผ่านโฟลเดอร์ pack ; Mac ทำ QA อัตโนมัติ + ntfy ; STP ทำบนมือถือล้วน
B มือถือล้วน ไม่ผ่าน Mac  STP ตรวจคลิปเองด้วย checklist ใน PHONE.txt ; ง่ายสุดแต่ไม่มี QA ffprobe (ขนาด/สัดส่วน/ความยาว)
C เหมือนเดิม (ลากลง Desktop)  ใช้ไม่ได้ถ้า Shopee ต้องทำบนมือถือ
```
เกณฑ์/ข้อควรระวัง:
- G7 บนมือถือ: 3 ข้อใน PHONE.txt (เฟรมแรก=ปัญหา / ทิศเดียวตลอด / เฟรมท้าย=ผล) ก่อนอัป ; ไม่ผ่าน = ห้ามกด Flow ซ้ำ prompt เดิม แจ้งผม
- rclone token Drive ~7 วัน (app โหมด Testing) หมด = ทางกลับ Mac ไม่ทำงาน -> ntfy เตือน ; ทางสำรองคือวิธี B
- ต้องยืนยัน: Flow ใช้บนมือถือได้ครบ (โหมด Start/End frame, เซฟลง Drive) ไหม ; ขนาดคลิป/เวลาอัป
- Reel ต้องใช้ -V ; Shopee Video ไม่มี Sub ID (ยอดดูในระบบ Shopee) -> วัดแยกกัน
- โค้ดที่เปลี่ยน (ไม่ทำตอนนี้): drive_sync (PHONE.txt + ชื่อไฟล์), reel_watch (ดู Drive เป็น source เพิ่ม), ntfy ข้อความ ; ที่เหลือใช้ของเดิม

### 12.1 จัดโฟลเดอร์ Drive ใหม่ (STP 16 ธ.ค.: Reel ใช้ 2 รูป + prompt ใหม่ -> ต้องวางใหม่) [STP ยืนยันโครงนี้แล้ว]
เดิม drive-sync ส่ง 4 รูป + Universal prompt ; ใหม่ส่งเฉพาะที่ Reel ใช้จริง

```
stp-picks-flow/<pack>/
  1-start-problem.png    <- images/1-problem.png (text-free)  เฟรมแรก
  2-end-result.png       <- images/4-result.png  (text-free)  เฟรมท้าย
  prompt.txt             <- reel-prompt.md แบบ A (Start/End) ของ pack  (ไม่ใช่ Universal เดิม)
  reel-caption.txt       caption Reel + ลิงก์ -V
  shopee-caption.txt     CAPTION / SEARCH / LINK
  PHONE.txt              ขั้นตอนบนมือถือ + ค่า Flow ตายตัว (9:16 / 10 วินาที / 720p / output 1 / ~30 credits) + checklist G7 (3 ข้อ) + ห้ามกดซ้ำ prompt เดิมถ้าไม่ผ่าน (retry ได้ 1 ครั้ง ด้วย account ที่ 2 โดยแก้ prompt/โหมด)
  extra/                 2-product.png, 3-in-use.png + prompt-4img.txt (แบบ B สำรอง ใช้เมื่อ Flow ไม่มีโหมด Start/End)
  clip.mp4               <- STP เซฟจาก Flow (ทางกลับ)
จบ: ย้ายทั้งโฟลเดอร์ไป _done/
```
- ไฟล์ชื่อเลขนำหน้า เรียงถูกในมือถือ ; ไม่ส่ง annotated/ (กัน callout หลุดเข้าคลิป)
- pack legacy ที่อยู่บน Drive แล้ว: ไม่แตะ (drive_sync เลือกรูปแบบตาม layout)
- โค้ดที่ต้องเปลี่ยน: drive_sync (รายการไฟล์ + text_files ใช้ reel-prompt ของ pack + PHONE.txt + extra/), test_drive_sync เพิ่ม fixture ba ; ทดสอบ dry-run บน packs-ba ทั้ง 4 pack

## 13. Reel = คลิปเดียวจาก Start/End image (ไม่ตัดต่อเป็นทางหลัก) DRAFT รอ STP review
STP 17 ธ.ค. เปลี่ยนทิศ: ไม่ stitch/ตัดต่อ ; เอารูปไปให้ Flow gen เป็นวิดีโอเลย (9:16, 10 วิ, 720p) ; ยังเป็นแผน ไม่มี code ; ไม่แตะ pack ที่ตั้งเวลาไว้แล้ว

### 13.0 ลำดับงาน: STORYBOARD ก่อน -> รูป -> prompt (STP 17 ธ.ค.)
```
(1) STORYBOARD ต่อสินค้า (สั้น ใน brief.json)  <- ต้นทางของทุกอย่าง
      scene | start | action (1 อย่าง) | end | invariants | seconds | callout
(2) derive brief รูป Start/End จาก storyboard (reel_start/reel_end; 13.4)
(3) gen/edit รูป Start + End (anchor เดียวกัน) -> G7b-in
(4) เติม Flow prompt กลาง 1 ใบ: กฎคงที่ + slot ต่อสินค้า (ดึงจาก storyboard) -> STP gen
```
- storyboard สั้น ไม่ใช่ storyboard.json ของ stitch: เก็บเป็นฟิลด์ใน brief.json (`reel_scene, reel_start, reel_action, reel_end, reel_keep, reel_secs, reel_callout`) ; script ตรวจครบก่อนไปข้อ 2
- ตอบ STP "Prompt กลางใช้ได้หมดไหม": กฎใช้กลางได้ทุกสินค้า (โครง + กันเพี้ยน) แต่ slot ต้องมาจาก storyboard ของสินค้านั้น ; prompt กลางเปล่าไม่มี slot = fail (ม่านม้วนไม่ถูกบอกว่าม่านต้องลงสุดแล้วหยุด -> ม่านเด้ง ; ม่านดาว LED ไม่ถูกบอกว่าไฟมีครบ 4 ต้นตั้งแต่ Start -> ไฟโผล่กลางคลิป)
```
FIXED (กลาง ทุกสินค้า)                       SLOT (ต่อสินค้า จาก storyboard)
- 10 วิ 720p 9:16 photorealistic             {scene}      ห้องน้ำ / ห้องนั่งเล่น
- 0-1 วิ ค้าง Start / 9-10 วิ ค้าง End        {start}      ขวด 5 ใบบนอ่าง / ไฟยังไม่ติด
- กล้องนิ่งสนิท (static) ห้าม push-in/dolly     {action}     มือหยิบขวดขึ้นชั้น / กดรีโมท
- 1 action ต่อเนื่อง ไม่ตัดภาพ ไม่ morph       {end}        ขวดบนชั้น / ไฟติดครบ
- ห้ามของใหม่ ห้ามหายระหว่างคลิป              {invariants} ชั้นไม่ขยับ / จำนวนไฟคงที่
- มือไม่เห็นหน้า ไม่มี text/โลโก้
- ห้ามเขียนคำอุปกรณ์กล้อง (tripod/ขาตั้ง/rig) ใน prompt (Flow วาดออกมา)
- state change สั้น ~0.5 วิ ไม่ fade 6 วิ ; สินค้า self-state (ไฟ) ใช้ reel_mode: stitch (13.11)
```
ตัวอย่างสั้น (ที่ slot ทำงาน)
```
ม่านม้วน  start: ม่านลงครึ่ง แดดจ้า | action: มือดึงเชือกลง | end: ม่านลงสุด ห้องร่ม
          invariants: กรอบหน้าต่าง/ผนัง/แสงนอกม่านเท่าเดิม ; ม่านลงทางเดียว ไม่เด้ง
ชั้นวาง   start: ชั้นเปล่าติดผนัง + ขวด 5 ใบกองบนเคาน์เตอร์ | action: มือหยิบขวดขึ้นชั้นทีละใบ
          end: ขวดเรียงบนชั้น เคาน์เตอร์โล่ง | invariants: ชั้นไม่ขยับ ขวดคงที่ 5 ใบ
```
- ที่ไหนเขียนด้วย AI: storyboard 1 call ใน brief call เดิม (ข้อ 1) ; slot ดึงด้วย script ; AI แค่ขัดคำ prompt กลางรอบเดียว ไม่เขียนใหม่ทั้งใบ
- ผล: 13.4 "reel_start/reel_end" ต้อง derive จาก storyboard ไม่ใช่เดาจากรูป role เดิม ; 13.6 ด้านล่างคือไฟล์ storyboard.json ของ stitch เท่านั้น (fallback) ไม่ใช่ storyboard สั้นนี้

### 13.1 ทำไม (บทเรียน 17 ธ.ค. ม่านดาว)
- Flow morph ล้มเพราะรูปแรกไม่มีไฟ -> ไฟ LED โผล่กลางคลิป (object pop)
- สาเหตุอยู่ที่ "รูป" ไม่ใช่ตัว Flow: ถ้าของทุกชิ้นใน End มีอยู่แล้วใน Start Flow ทำเป็นการกระทำจริงได้ ไม่ต้องเสก

### 13.2 กฎ Start/End (บังคับทุก Reel)
```
a. ของทุกชิ้นใน End ต้องมีอยู่แล้วใน Start ; ตัวสินค้าเห็นชัดใน Start เสมอ
   เปลี่ยนได้แค่ STATE (ขึ้น/ลง ปิด/เปิด เปียก/แห้ง) หรือ POSITION (ย้ายของ)
b. ฉาก มุมกล้อง แสง เหมือนเป๊ะ Start vs End (ต่างแค่ของที่ขยับ)
c. 1 คลิป = 1 การกระทำด้วยมือ/ของ ที่ทำได้จริงใน 8-10 วิ (ดึงม่าน กดรีโมท ปั่นม็อบ ย้ายขวดขึ้นชั้น)
d. ไม่มี text/โลโก้/ไฟ/ควัน/ของใหม่ที่ไม่อยู่ใน Start
```
ตัวอย่าง (ไม่ยาก)
```
สินค้า        Start (ปัญหา + สินค้าอยู่แล้ว)          action 8-10 วิ        End (เฟรมเดียวกัน)
ชั้นวาง       ชั้นเปล่าติดผนังแล้ว + ขวดกองบนเคาน์เตอร์   มือหยิบขวดวางบนชั้น    ขวดเรียงบนชั้น เคาน์เตอร์โล่ง
ม่านม้วน      ม่านลงครึ่ง แดดจ้า                       มือดึงเชือก           ม่านลงสุด ห้องร่มเย็น
ม็อบถังปั่น    มือบิดม็อบเปียกโชก                       มือกดด้ามปั่น          ผ้าม็อบหมาด ตะกร้าปั่นแล้ว
ไฟม่านดาว    ม่านไฟแขวนแล้วแต่ไฟปิด                   มือกดรีโมท            ไฟติดทั้งหน้าต่าง
```
ตัวอย่าง before/after ชั้นวาง (ผิด vs ถูก)
```
ผิด  Start: เคาน์เตอร์มีขวดกอง (ไม่มีชั้น)  -> End: ชั้นโผล่ + ขวดเรียง   (ชั้นเป็นของใหม่ = pop-in)
ถูก  Start: ชั้นเปล่าติดผนังอยู่แล้ว + ขวดชุดเดิมกองบนเคาน์เตอร์
     End:   ฉาก/มุม/แสงเดิม ขวดชุดเดิมเรียงบนชั้น เคาน์เตอร์โล่ง มือหยิบขวดออกได้ง่าย
     Flow:  มือหยิบขวดขึ้นชั้นทีละชิ้น ~8-10 วิ (ชั้นไม่ขยับ ขวดไม่เพิ่ม/ไม่หาย)
```

### 13.3 Reel-suitability check ตอนเลือกสินค้า (step 3 shortlist, ก่อนติด -V)
- Reel pick (-V) ต้องผ่าน: เห็นการเปลี่ยนจาก 1 action ด้วยตา ใน 8-10 วิ ; สินค้าอยู่ใน Start ได้โดยไม่ต้องเสก
- ไม่ผ่าน = ไม่มี Reel (ยังโพสต์รูปตามปกติ ไม่ติด -V): สินค้าผลช้า/มองไม่เห็น เช่น สเปรย์ ขวดน้ำ ไรฝุ่น ; สินค้ายากต้องหลาย action
- ไม่ฝืนหา workaround ให้เคสยาก ; code: ฟิลด์ `reel_ok` + เหตุผลใน product.json (เติมเมื่อ shortlist) ; ไม่ผ่านจะไม่สร้าง -V link / reel-caption

### 13.4 Brief + รูป: ออกแบบ Start/End ตั้งแต่ pack gen
- Start = รูปปัญหา + สินค้ามี ; End = เฟรมเดิมหลัง action เดียว
- role เดิม 1-problem / 4-result ที่ตรงกฎ 13.2 ครบ -> ใช้เป็น Start/End เลย
- ถ้าไม่ตรง (เช่น 4-result เปลี่ยนมุม/แสง) -> brief เพิ่ม `reel_start` / `reel_end` gen เป็น edit จาก anchor เดียวกัน (รูป 2-product) ไม่ gen ใหม่จากศูนย์ ; ไฟล์ `reel-start.png`, `reel-end.png` (ไม่ขึ้นโพสต์)
- brief.json เพิ่ม: `reel_action` (1 ประโยค), `reel_keep` (ของที่ต้องคงเหมือนเดิม), `reel_change` (state/position ที่เปลี่ยน) ; `render-brief` ใส่ลง prompt ของ edit
- prompt.txt (Start/End) ยังเป็นอินพุตหลักของ Flow ; Drive 12.1 คงเดิม: `1-start-problem`, `2-end-result`

### 13.5 QA gate G7b (revised) : ตรวจก่อนส่ง STP gen และหลัง gen
```
G7b-in  (ก่อน gen, ตรวจคู่ Start/End)       script + ตา
  - object-existence: ทุกชิ้นใน End อยู่ใน Start (ตาเทียบ + list reel_keep ใน brief)
  - scene lock: มุม/แสง/ฉาก/ตำแหน่งสินค้าไม่เปลี่ยน (pre_qa: คล้ายกันเชิงภาพ เกณฑ์ตั้งตอน P5b)
  - single action: reel_action มี 1 ประโยค 1 การกระทำ ; reel_ok=true
  - prompt ไม่มีคำ tripod/ขาตั้ง/dolly/push-in ; ระบุ "กล้องนิ่งสนิท" ; state change ~0.5 วิ
  - reel_mode: สินค้าไฟ/เปลี่ยนสถานะเอง = stitch (13.11) ไม่ส่งเข้า morph Start/End
  - PHONE.txt checklist: STP แนบไฟล์ reel-start/reel-end ของ pack นี้ใน Flow จริง (เห็น thumbnail ถูกฉาก) ก่อนกด gen
G7b-out (หลัง gen คลิป, ดูเฟรม 0/ครึ่ง/ท้าย)   ตา
  - no pop-in: ไม่มีของโผล่/หาย/เปลี่ยนรูปกลางคลิป
  - เฟรมแรก = Start, เฟรมท้าย = End ; ทิศถูกตลอด ; ไม่มี text/โลโก้
  - ไม่มีอุปกรณ์กล้อง (ขาตั้ง) โผล่ในเฟรม ; ฉากตรงไฟล์ที่แนบ (ไม่ใช่ฉากที่ Flow สร้างเอง)
```
- G7b-in ไม่ผ่าน = แก้รูป (regen เฉพาะ reel-end) ก่อนให้ STP ไป gen ; ลำดับ: G7b-in -> STP gen -> G7b-out -> G7 (ffprobe) -> STP อัป (ใส่เพลง)

### 13.6 storyboard.json / reel_stitch = FALLBACK เท่านั้น
- ใช้เมื่อคลิปที่ได้ต้อง trim/ชะลอ/เติมข้อความ (เช่น ได้ 8 วิ ต้องยืด, ต้องการ callout text) ; ไม่สร้าง default
- reel_stitch.py (branch นี้) คงไว้ ; storyboard.json สร้างเฉพาะเมื่อ fallback ถูกเรียก (script skeleton จาก callout ; AI ขัดข้อความ 1 call) ; ความยาว >= 12 วิ เฉพาะ fallback
- Reel หลัก = 10 วิ (ตามเพดาน Flow) ไม่บังคับ 12 วิ

### 13.7 Token / Fail handling
- script-first: reel_ok, reel_keep check, G7b-in pre_qa เป็น code ; AI เพิ่มแค่ 1 บรรทัด reel_action ต่อ pack ใน brief call เดิม ; ไม่เพิ่มรอบดูรูป (ดู Start/End รอบเดียวพร้อม G3/G4)
- (สินค้าไฟ ดู 13.12 ข้อ 7: พลาด 1 รอบ -> hard cut reel_stitch ไม่ gen ใหม่)
- gen ไม่ผ่าน G7b-out: retry 1 ครั้งด้วย account ที่ 2 + เปลี่ยน prompt/โหมด (ห้ามซ้ำ) ; ไม่ผ่าน = fallback 13.6 ถ้าแก้ด้วย trim ได้ มิฉะนั้นข้าม Reel วันนั้น (ไม่กระทบโพสต์รูป)

### 13.8 ต่างจากฉบับก่อน (storyboard-first) และ as-is
```
ฉบับก่อน (stitch)               ฉบับนี้
หลาย shot hard cut + text        คลิปเดียว Start->End
storyboard.json เป็นสัญญา         storyboard สั้น (reel_* ใน brief) ก่อนรูปเสมอ ; storyboard.json = fallback
>= 12 วิ                         10 วิ (12 วิเฉพาะ fallback)
G7b เช็ครอยต่อ/ข้อความ            G7b เช็ค object-existence/single action/no pop-in/scene lock
ทุกสินค้ามี Reel                  เฉพาะสินค้าผ่าน reel_ok
```
กระทบ: shortlist (reel_ok), brief.py (reel_*), pre_qa (G7b-in), video_prompt.py, rules/video.md + image.md, PHONE.txt, reel_stitch.py (ลดบทบาท)

### 13.9 Test plan
- unit: reel_ok=false -> ไม่สร้าง -V/reel-caption ; brief ที่ขาด reel_action/reel_keep fail ; object-existence lint (End มีของที่ไม่อยู่ใน reel_keep = fail)
- ตา: ชั้นวาง/ม่านม้วน/ม็อบ 3 pack ผ่าน G7b-in ; ม่านดาวเป็น regression (Start ต้องมีม่านไฟ ไฟปิด)
- gen จริง 1 สินค้าใน Flow เทียบ G7b-out

### 13.11 บทเรียนทดสอบ Flow (17 ธ.ค. ไฟโซลาร์, 3 gens)
```
1. Flow อาจทิ้งสินค้าที่ "ดับ/ไม่ active" จาก Start แล้วสร้างใหม่ตอนติด = pop-in
   -> สินค้าไฟ/เปลี่ยนสถานะเอง: วางแผน hard cut ดับ->ติด ตั้งแต่ต้น (ต่อจาก 1 gen, fallback reel_stitch)
   -> ใส่ storyboard: reel_mode: stitch (default = morph)
2. ห้ามเขียน tripod/ขาตั้ง/อุปกรณ์กล้องใน prompt (Flow วาดออกมาในฉาก)
3. ระบุ "กล้องนิ่งสนิท" ; push-in/dolly ทำให้ Flow สร้างของเพิ่มเอง
4. state change สั้น ~0.5 วิ ไม่ใช่ fade 6 วิ
5. ตรวจว่า STP แนบไฟล์ Start/End ของ pack นั้นใน Flow จริง (เคยรันแล้วฉากหาย = Flow สร้างฉากเอง)
   -> เพิ่มใน PHONE.txt checklist + G7b-in (pre-gen check)
```
- ที่แก้ในแผนแล้ว: FIXED list ใน 13.0 (กล้องนิ่งสนิท, ห้ามคำอุปกรณ์กล้อง, state change สั้น) + G7b-in/out ใน 13.5
- กระทบโค้ด (ยังไม่ทำ): brief.py (reel_mode), video_prompt.py (FIXED + ตรวจคำต้องห้าม), drive_sync (PHONE.txt checklist)

### 13.12 กฎรูป Reel เพิ่ม (STP 18 ธ.ค. OK) : Start ตามชนิดสินค้า + ลำดับ gen
```
1. รูปโพสต์ไม่เปลี่ยน: 1 ปัญหา (ไม่มีสินค้า) > 2 สินค้า > 3 ใช้งาน > 4 ผลลัพธ์
2. Reel Start ตามชนิดสินค้า (brief: reel_start_source = image1 | new_edit | none)
   state-change (ม่านม้วน, ไฟ, ม็อบ)     -> image1  ใช้ 1-problem เป็น Start (ของอยู่ในเฟรมแล้ว)
   storage (ชั้นวาง, กล่อง, ตะขอ)          -> new_edit  +1 gen `reel-start.png` แก้จากรูป 4
                                              (สินค้าเปล่าติดตั้งแล้ว ของยังรก) เพราะ 1-problem ไม่มีสินค้า
   ยากจะโชว์                               -> none  ไม่มี Reel (เหมือน reel_ok=false, 13.3)
   End = รูป 4 เสมอ
3. ลำดับ gen: รูป 4 ก่อน แล้ว edit ย้อน -> 1 -> reel-start -> 2 -> 3
   (ฉาก มุม แสง ตรงกันทุกใบ ; เสริมกฎ anchor ใน 13.4)
4. Reel action ย้ายของไม่เกิน 3-5 ชิ้น (มากกว่านี้ Flow ทำไม่ทันใน 10 วิ แล้วเสกของแทน)
5. prompt ห้ามคำเรื่องกล้อง (tripod, push-in, zoom, dolly) -> เขียน "static shot / ภาพนิ่ง" (ซูมแล้ว Flow เสกของเพิ่ม)
6. QA ก่อนขึ้น Drive (G7b-in) นับของ End เทียบ Start: ทุกชิ้นใน End มีใน Start จำนวน+ตำแหน่งตรง
   ไม่ตรง = แก้รูปก่อน ไม่เสีย credit Flow
7. สินค้าไฟ: Flow พลาด 1 รอบ -> ตัดตรง ดับ->ติด ด้วย reel_stitch (hard cut) แทน gen ใหม่
```
- gen order ใหม่ (ต่อ pack, สอดคล้อง P1 gen 2 wave): wave1 = รูป 4 ; wave2 = edit จากรูป 4 -> 1, [reel-start ถ้า new_edit], 2, 3
- brief.json เพิ่ม `reel_start_source` ; `render-brief` สร้าง prompt reel-start (edit จากรูป 4) เฉพาะ new_edit ; `reel_action` ต้องระบุจำนวนของที่ย้าย <= 5 (lint)
- G7b-in เพิ่ม: นับ object End vs Start ด้วยตารอบเดียวพร้อม G3/G4 ; prompt lint ห้ามคำกล้อง (เพิ่ม zoom)
- cost/token: new_edit +1 image gen (ใช้ credit รูป ไม่ใช่ Flow ; ~1 edit ต่อ pack storage) ; ไม่เพิ่มรอบ AI ดูรูป ; fallback stitch ประหยัด Flow credit ~30 ต่อการ retry ไฟ
- กระทบโค้ด (ยังไม่ทำ): brief.py (reel_start_source, ลำดับ gen), gen_images.py (wave), pre_qa (G7b-in นับ/lint), video_prompt.py (คำต้องห้าม), reel_stitch.py (fallback ไฟ)

### 13.10 สถานะ
DRAFT ; ไม่ทำก่อนมี STP OK ; ลำดับเสนอ: P5b หลัง P5 (reel_ok + reel_* ใน brief + G7b)
