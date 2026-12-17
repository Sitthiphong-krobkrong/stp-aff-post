# AS-IS vs TO-BE: flow โพสต์ scrape -> measurement (DRAFT รอ STP review)

> snapshot as-is วันที่ 16 Dec 2026; แก้เวลาใน code วันที่ 17 Dec 2026 แล้ว (12:00/19:30, Reel 20:30) แต่ P0-P7 ยังเป็นแผน
> as-is = พฤติกรรมจริงจาก code + rules ปัจจุบัน (scripts/, rules/) | to-be = before/after flow
> รายละเอียดเกณฑ์ผ่าน/ไม่ผ่านของ to-be ทุกข้อ: `docs/plans/before-after-flow.md` หัวข้อ A (ไฟล์นี้เป็นสรุปเทียบ ถ้าขัดกันให้ยึดไฟล์นั้น)
> ป้าย: SAME เหมือนเดิม | CHG เปลี่ยน | NEW ใหม่ | ผู้ทำ: SYS=script, AI=Claude, STP

## 1. Diagram

### AS-IS (ตอนนี้)
```
weekly ntfy (อา 18:00)
   |
 1 scrape (STP paste snippet) -> 2 filter (SYS gate) -> 3 shortlist 07:30 + veto 12 ชม. (STP เลือก)
                                                            |
 4 links A/B + -V (STP paste -> offer_apply -> verify_link) |
                                                            v
 5 auto-prepare 19:35: prepare + prewrite (AI: caption + brief hero/close-up/wide/context) + render-brief
                                                            |
 6 gen 4 ใบขนาน (codex, 120 วิ/ใบ, retry 2) ----------------+
                                                            |
 7 pre_qa (0 token) -> qa --check-only -> AI visual QA (combined-preview) -> regen.json ถ้าตก
                                                            |
 8 callout (AI เขียน 1 ข้อความ/ใบ) -> overlay.py ลูกศร -> ตาเช็ค
                                                            |
 9 caption (AI, lint-caption --sync, score >= 8.0, A/B hook)
                                                            |
10 review sheet ntfy -> STP preview/OK (มือถือ)
                                                            |
11 fb_post photos --live (12:00/19:30, ป้าย AI ผ่าน API, ตะกร้าขึ้นเอง) -> mark-scheduled
                                                            |
12 drive-sync (generated/ 4 ใบ + Universal prompt + reel/shopee caption)
                                                            |
13 Flow clip (STP กดเอง, Universal prompt, 4 รูปตามลำดับ) -> video_ingest QA (ffprobe) -> reel_watch -> fb_post reel 20:30 (-V)
14 Shopee Video (STP มือ)
15 mark-published (12:15/19:45; 21:15 สำหรับ pack เดิม) -> import click report -> ab-report / weekly-report (จันทร์ 09:00)
```

### TO-BE (before/after)
```
weekly ntfy (อา 18:00)
   |
 1 scrape -> 2 filter + ba-fit(NEW) -> 3 shortlist + ธง Reel motion ปลอดภัย(NEW) -> 4 links A/B + -V
                                                            |
 5 brief v2 (AI Opus): problem/product/in-use/result + edit_base(NEW)   [G1]
                                                            |
 6 gen WAVE 1: 2-product, 3-in-use  [G2] ----fail: regen เฉพาะใบ, wave 2 ห้ามเริ่ม
                                                            |
 7 gen WAVE 2: 1-problem, 4-result แก้จากรูป wave 1 (edit, >=900 วิ)(NEW)
                                                            |
 8 image QA [G3 scene-lock/สัดส่วน/ปัญหา-ผลตรง + G4 crop มือถือ] ----fail: regen <= 2 รอบ แล้วหยุดแจ้ง STP
                                                            |
 9 callout story 4 ใบ -> 10 callout QA [G5 ลูกศร/ไม่ทับ/friend-talk/เป็นเรื่องเดียว]
                                                            |
11 caption: v9 + Shopee (+ Reel -V เฉพาะ Reel pick) -> 12 caption QA [G6 lint ba]
                                                            |
13 check-pack + qa-report G1-G6 [G8] -> 14 STP preview [G9] (ชุดรูปผ่านครบ; G7 ตรวจ Reel ภายหลัง)
                                                            |
15 fb_post schedule (ชุดใหม่) / STP สลับในโพสต์เดิม -> 16 ป้าย AI + ตะกร้า -> 17 drive-sync (images/ + reel-prompt ของ pack)
                                                            |
18 Flow clip คลิปเดียวจาก Start/End (NEW; ของใน End ต้องอยู่ใน Start, 1 action, 10 วิ; before-after-flow ข้อ 13) -> 19 clip QA [G7b-in/out + G7] -> 20 Reel (-V เฉพาะสินค้าผ่าน reel_ok)
21 Shopee Video (STP มือ)
22 measurement: export click+conversion -> import -> report แยก layout ba vs legacy (NEW)
```

## 2. เทียบทีละ step

| # | step | AS-IS: ใคร / output / gate / fail | TO-BE: ใคร / output / gate / fail | สถานะ |
|---|---|---|---|---|
| 1 | scrape | STP paste snippet ใน Console (~40 วิ); `offer-scrape-<date>.json`; gate = import ได้; fail = STP ทำซ้ำ (ห้ามยิง GraphQL/headless) | เหมือนเดิม | SAME |
| 2 | filter | SYS `product_select`: ราคา 100-400, ยอด >= 5k, rating >= 4.8, ของใช้บ้าน, ไม่ซ้ำ type, ไม่รีโพสต์ 14 วัน, blocklist; ตก = ไม่เข้า shortlist | + ba-fit: ถ่ายปัญหา/ผลเป็นภาพเดียวได้, ฉากอยู่ใน room library; ตอบไม่ได้ = ไม่เสนอ | CHG |
| 3 | shortlist | SYS grid daily 07:30, veto 12 ชม., STP เลือกเลข; ไม่ตอบ = auto-prepare ใช้ลำดับระบบ | + ธง Reel "motion ปลอดภัย/ทิศชัด" | CHG (เล็ก) |
| 4 | links | STP paste -> `offer_apply`; `verify_link` (item_id, Sub ID, ราคา/สต็อก/ค่าคอมสด); fail = ห้ามเข้า brief สลับ spare | เหมือนเดิม | SAME |
| 5 | brief | AI (prewrite) เติม brief.json: hero/close_up/wide_angle/context; SYS `render-brief` + validator (hand ใน context, ไม่ % ฯลฯ); fail = แก้แล้ว render ใหม่ | AI Opus brief v2: problem/product/in_use/result + edit_base + changes + action_direction; validator ตาม layout; G1 = ปัญหาไม่มีสินค้า/ผลตอบปัญหา/ไม่ overclaim; fail = แก้ brief (ไม่เสียเครดิต) หรือสลับสินค้า | CHG |
| 6 | gen wave 1 | SYS `gen_images` 4 ใบขนาน (codex), timeout 120 วิ/ใบ, retry 2, ไฟล์ `generated/01-04`; ล้มครบ = ntfy | wave 1 = 2-product + 3-in-use (`images/`); G2 pre_qa+ตา; fail = regen เฉพาะใบ, ไม่เริ่ม wave 2 | CHG |
| 7 | gen wave 2 | (ไม่มี) | SYS edit-mode แก้จากรูป wave 1 -> 1-problem + 4-result; timeout >= 900 วิ; fail = retry 2 แล้ว ntfy | NEW |
| 8 | image QA | SYS `pre_qa` (ขนาด/ภาพเปล่า/exposure/ซ้ำ/hero+close-up อยู่กลาง/room-check) + `qa --check-only` + AI ดู combined-preview; fail = regen.json | + G3: scene-lock 1 vs 4, สัดส่วนจริง, ปัญหา "เห็นจริง/ไม่มีสินค้า", ผลตรงปัญหา; G4 crop มือถือ; role-aware threshold; ตา Opus ดูทีละใบ; fail = regen <= 2 รอบ แล้วหยุดแจ้ง STP | CHG |
| 9 | callout | AI เขียน 1 ข้อความ/ใบ (2 บรรทัด) + ตำแหน่ง; SYS `overlay.py` ลูกศร | สคริปต์ 4 ใบเป็นเรื่องเดียว key = role; ใบ 2 "เลย..."; friend-talk | CHG |
| 10 | callout QA | ตาเช็คว่าลูกศรไม่ทับตัวหนังสือ/สินค้า (กฎ QA); ไม่มี lint | SYS callout-lint (คำเขียน/overclaim/ความยาว/safe-zone) + ตา: ปลายลูกศรตรงเป้า, ไม่แตะสินค้า/โลโก้, อ่านเป็นเรื่องเดียว (G5); fail = แก้ข้อความ/ตำแหน่ง ไม่ regen | CHG |
| 11 | caption | AI เขียน caption.txt (angle/hook 8 แบบ, A/B), score >= 8.0; ตอนนี้ยังมี ✨/bullet ในคิวเดิม | v9 caption + shopee-caption ทุก pack; reel-caption (-V) เฉพาะ Reel pick | CHG |
| 12 | caption QA | SYS `lint-caption --sync` (CTA ท้าย, hashtag 3-6 + 2 บังคับ, banned phrase, emoji <= 2, hook/BODY_TOO_THIN) | lint โหมด ba (รูปทรง v9, emoji 0, ไม่ bullet, ความยาว, ลิงก์ A/B ตรง product.json; ตรวจ -V เฉพาะ Reel pick) (G6) | CHG |
| 13 | final check | `check-pack` = lint caption + validate brief | + qa-report.md G1-G6 ครบ + image_paths/annotated 4 ใบ/caption 2 ไฟล์ (+ reel-caption เฉพาะ Reel pick) (G8); G7 ตรวจคลิปภายหลัง | CHG |
| 14 | STP preview | review sheet ntfy; STP approve จากมือถือ | เหมือนเดิม แต่เห็นเฉพาะชุดที่ผ่าน G1-G8 (บังคับด้วย gate) (G9) | CHG (เล็ก) |
| 15 | ตั้งเวลา FB | SYS `fb_post photos --live` หลัง STP OK; `mark-scheduled`; <= 2 โพสต์/วัน | pack ใหม่อยู่ ready-to-post จนตั้งเวลาแล้วจึงย้าย scheduled; โพสต์ที่ตั้งไว้แล้ว = STP สลับรูป+caption เองใน Business Suite (ไม่ลบ) | CHG |
| 16 | ป้าย AI + ตะกร้า | รูป: ป้าย AI ผ่าน API, ตะกร้าขึ้นเอง; Reel: STP ใส่เอง; เช็คบนมือถือ | เหมือนเดิม + โพสต์ที่ STP สลับมือต้องใส่ป้าย AI เอง/เช็คตะกร้า | SAME (+ข้อควรระวัง) |
| 17 | drive-sync | SYS rclone: `generated/` 4 ใบ + prompt.txt (Universal) + reel-caption + shopee-caption; token ~7 วัน; ล้ม = ข้าม best-effort | โครง Drive ใหม่ (before-after-flow ข้อ 12.1): 1-start-problem + 2-end-result + prompt.txt ของ pack + captions + PHONE.txt + extra/ ; คลิปกลับมาที่ clip.mp4 | CHG |
| 18 | Flow clip | STP กดเอง; Universal Master Prompt verbatim, ref 4 ใบตามลำดับ role เดิม; 50 credits/วัน, ~30/คลิป (1 gen/วัน) | 2 account สลับ (~2 gen/วัน, วิดีโอวันละ 1 สินค้า); | Start=1-problem End=4-result, prompt ระบุทิศ/ห้ามย้อน, preflight, ใช้ images/ เท่านั้น | NEW |
| 19 | clip QA | SYS `video_ingest` (ffprobe: ยาว/9:16/ขนาด/codec) | + G7: เฟรมแรก=ปัญหา, ทิศถูกตลอดคลิป, เฟรมท้าย=ผล, สินค้าไม่เพี้ยน, ไม่มี text; fail = retry 1 ครั้งด้วย account ที่ 2 โดยแก้ prompt/โหมด (ห้าม prompt เดิมซ้ำ) ไม่ผ่านทั้ง 2 ครั้ง = ข้าม Reel วันนั้น | CHG |
| 20 | Reel | SYS `reel_watch` -> `fb_post reel` 20:30; ต้องมี -V และ Sub ID -V (fail closed); REEL_AUTO_LIVE=1 ถึงตั้งจริง; caption = caption รูป replace ลิงก์ | STP อัปเองเพื่อใส่เพลง (ไม่ใช้ auto reel_watch/fb_post reel); SYS เตรียม reel-caption.txt (-V) ให้ copy; ต้องตรวจ -V ก่อนวาง | CHG |
| 21 | Shopee Video | STP โพสต์เอง ไม่มี API/Sub ID | เหมือนเดิม ใช้ shopee-caption.txt + คลิปเดียวกัน | SAME |
| 22 | measurement | launchd import click-report; `ab-report` ตาม hook; weekly-report จันทร์ 09:00 + daily; ต้อง export ใหม่ (ข้อมูลหยุด 9 ธ.ค.) | + แยก layout ba vs legacy; pilot 4 ชุด = ชุดวัด; n >= 3/กลุ่ม | CHG |

หมายเหตุ as-is ที่ควรรู้: ตอนนี้ไม่มี gate ตรวจ "ปัญหา/ผลตรงกัน", scene-lock ระหว่าง 4 ใบเทียบกันเอง, callout lint, crop มือถือ และ clip QA เป็นแค่ไฟล์ (ทิศ/เนื้อหาไม่ถูกตรวจ) -> เคสม่านม้วนทิศผิดผ่าน QA เดิมได้

## 3. Gap list: ต้องเปลี่ยนอะไร

### code (ไม่แก้ตอนนี้ รอ STP OK; แยก phase ตาม before-after-flow.md ข้อ 3, 5)
```
P0 pack_layout.py ตัวเดียวรู้ชื่อไฟล์/โฟลเดอร์ (ตอนนี้ hardcode 01-hero.. ใน ~14 ไฟล์: prepare_assets, qa_assemble, gen_images, pre_qa,
   room_check, drive_sync, flow_prep, review_sheet, auto_gen, video_flow, video_ingest, video_prompt, pipeline.py, brief.py)
P1 brief.py/stage_rules/gen_images: shots problem/product/in_use/result, 2 wave, edit prompt, timeout แยก edit
P2 pre_qa/room_check/qa_assemble: threshold ตาม role, scene-lock 1 vs 4, crop-sim, qa-report.md
P3 overlay/qa_assemble + callout_lint + config/callout_words.json (key = role)
P4 caption_lint โหมด ba + hook type "problem" + reel-caption.txt เป็นไฟล์หลัก (fb_post.reel_caption, drive_sync.short_reel_caption, reel_watch.shopee_text)
P5 video_prompt/video_flow/video_ingest: variant before-after-v1 + preflight + กฎ G7 ; rules/video.md
P6 fb_post (image_paths ใน post.json), drive_sync, lifecycle/archive/pack_status/dashboard รองรับ layout
P7 rules/*.md + skills 4 ตัว + auto_gen prompt + stage_rules ; weekly_report/ab-report แยก layout
```
### process / ของที่ต้องตัดสินหรือเก็บข้อมูลก่อน
```
[STP] แคปหน้า feed มือถือของ 4 โพสต์ pilot -> วัด safe-zone จริง (ตอนนี้เป็นค่าชั่วคราว)
[STP] ตอบข้อ 8 ใน before-after-flow.md (ทำมือ 18-20 ธ.ค. ก่อน code? สลับ FB มือ? A/B หลัง v9?)
[STP] export click + conversion report ใหม่ (ก่อนวัดผล pilot)
[AI]  วัดเวลา gen จริงต่อ wave เพื่อตั้ง timeout + เวลา auto-prepare 19:35
[AI]  ตัดสิน threshold scene-lock/crop จากรูป pilot 16 รูปเทียบกับสายตา STP
[STP] เรื่อง Reel: roller-blind (คืนนี้), wall-shelf (17 ธ.ค.) ยังเป็นคลิปเก่า ต้องสั่งแยก
กฎกลาง: ไม่ผ่าน gate ที่ script ยังไม่มี = AI+STP ตรวจมือตามเกณฑ์เดียวกัน (ไม่ลดเกณฑ์)
```

## 4. ส่วนไหนใช้ code ล้วน / ต้องใช้ AI (สรุปเสนอ 16 ธ.ค.)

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

งบ token ของ to-be: ดู `before-after-flow.md` ข้อ 10 (คุมให้ไม่เกิน as-is: script ก่อน AI, sheet รวม 1 call, 1 call/stage, Sonnet เป็นหลัก)

Reel = คลิปเดียวจาก Start/End image, storyboard/stitch เป็น fallback (DRAFT): ดู `before-after-flow.md` ข้อ 13
