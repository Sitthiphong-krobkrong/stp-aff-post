# HANDOFF — สถานะล่าสุดสำหรับ session ใหม่

> generated 2026-12-22T09:20+07:00 โดย `python3 scripts/pipeline.py handoff`
> session ใหม่: อ่านไฟล์นี้ก่อน แล้วค่อยอ่าน `rules/core.md` + ไฟล์ stage ที่จะทำ

## AUTO (จาก script)

### Git
- branch: `feat/ba-brief-v2`
- uncommitted:
```
 M config/product_types.json
 M config/room_plates.json
 M data/ab_state.json
 M data/fb_insights.json
 M data/tune_pending.json
```
- unpushed:
```
1708ae2 chore: pause all phone/macOS alerts behind NOTIFY_ENABLED, log to output/notify_log.jsonl
c8d3113 docs: handoff/report/budget rules and end-to-end workflow overview draft
0131883 docs: handoff dish rack swap done with new images 2-4
6245313 docs: handoff dish rack images 2-4 re-rendered, FB swap pending
```
- recent commits:
```
1708ae2 chore: pause all phone/macOS alerts behind NOTIFY_ENABLED, log to output/notify_log.jsonl
c8d3113 docs: handoff/report/budget rules and end-to-end workflow overview draft
0131883 docs: handoff dish rack swap done with new images 2-4
```

### Pipeline status
```
=== Pack Plan (ใครต้องลงมือ + คำสั่ง) ===
  batch: qa_overlay=4, caption=1, ref_512=7, offer_live=1, sub_id_link=6 (รวม 19 pack)
  [STP] shortlist 2026-12-15 รอเลือกเลข -> python3 scripts/candidate_grid.py output/.handoff/shortlist-2026-12-15.json
  [STP] shortlist 2026-12-19 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-19.png
  [STP] shortlist 2026-12-21 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-21.png
  [STP] shortlist 2026-12-25-pick รอเลือกเลข -> open output/.handoff/shortlist-2026-12-25-pick.png
  [STP] shortlist 2026-12-27 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-27.png
  [STP] shortlist 2026-12-28 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-28.png
  [AI] 2026-12-26_1200-vacuum-bag-ba: visual QA + callout + overlay แล้ว dry-run
      $ python3 scripts/pipeline.py qa --help  # pack: output/ready-to-post/2026-12-26_1200-vacuum-bag-ba
  [AI] 2026-12-26_1930-papaya-slicer-ba: visual QA + callout + overlay แล้ว dry-run
      $ python3 scripts/pipeline.py qa --help  # pack: output/ready-to-post/2026-12-26_1930-papaya-slicer-ba
  [AI] 23518919682-โฟมแท่งปักดอกไม้-โฟมทำช่อดอกไม้-แท่งโฟม-: เขียน caption
      $ python3 scripts/pipeline.py lint-caption --package output/research/01-scrapes/prepare-2026-12-19/23518919682-โฟมแท่งปักดอกไม้-โฟมทำช่อดอกไม้-แท่งโฟม- --sync
  [STP] 40022904218-โปรคู่ผิวสวย--กลูต้าซากุระพีช1ห่อ+-คอลลา: รูป listing โหลดไม่ได้
      $ python3 scripts/pipeline.py prepare --help
  [STP] 28809654390-เสื้อรัดอก-พร้อมสายจูง-สายจูง-สายจูงสัตว: รูป listing โหลดไม่ได้
      $ python3 scripts/pipeline.py prepare --help
  [STP] 55200095037-cleamix-ผงขจัดคราบ-ขจัดคราบเสื้อผ้าฝังแน: offer evidence ยังไม่ผ่าน
      $ python3 scripts/offer_snippet.py --packs   # ถ้า offer_apply บอก manual ให้รัน offer-verify ตามที่พิมพ์
  [STP] 22703136360-🍭ถุงอัดสูญญากาศ🍭16x24-17x25-18x25-20x25-: ต้องมี link A/B + offer สด
      $ python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py
  [STP] 40360332677-ไฟตาข่ายแสงอาทิตย์ขนาด-3mx2m,-ไฟแสงอาทิต: รูป listing โหลดไม่ได้
      $ python3 scripts/pipeline.py prepare --help
  [STP] 52257096140-ไม้ค้ำต้นไม้ยาว-60-180ซม-วัสดุทำจากเหล็ก: รูป listing โหลดไม่ได้
... (+95 lines, run the command for full output)
```

> queue/run-log: รัน `pipeline.py queue` / `pipeline.py run-log` เอง (ไม่ใส่ที่นี่เพื่อลด token)

## MANUAL (Claude session ที่ปิดงานเป็นคนกรอก)

<!-- MANUAL:START -->
### สถานะ 22 ธ.ค. ~09:30 (2 pack 26 ธ.ค. ตั้งเวลาบน FB แล้ว ทั้งคู่ unpublished + ป้าย AI; STP สั่ง "โพส face แล้วลง handoff เก็บอื่นไว้ทำต่อ")
- ตั้งเวลา: 26 ธ.ค. 12:00 ถุงสุญญากาศ post 1396554406882557_122111380995572380 / 19:30 มีดขูดมะละกอ Kiwi post 1396554406882557_122111382003572380 (ตรวจกับ Graph API: is_published=false, เวลาตรง, รูป 4 ใบเรียง problem/product/in-use/result); pack อยู่ output/scheduled/2026-12-26_*-ba (mark-scheduled แล้ว); ไม่แตะโพสต์อื่น
- แก้หลัง STP ดู: ถุง = คำใหม่ ใบ 1 "ผ้าห่ม 3 ผืน/กินที่ทั้งชั้น" ใบ 4 "ผ้าห่มเท่าเดิม/ชั้นมีที่เหลือ" + hook/บรรทัดแรก caption 3 ไฟล์ตรงกัน; Kiwi ใบ 4 แก้เฉพาะเส้นให้บางกองหลวมเหมือนใบ 3 (Codex 1 call ด้วยมือ ใส่ path image-generation.md ท้าย prompt; ของเดิม images/archive/4-result_v1.png); ลูกศรชี้เส้นแล้ว; overlay.py ระยะบรรทัดเท่ากัน (ฐานบรรทัดเดียว)
- เวลา+token ทั้งหมด (docs/poc/2026-12-26-flow-log.md): เริ่ม 08:45 ตั้งเวลาเสร็จ ~09:30 = ~45 นาทีรวม STP; Claude tool-log 5 step out ~80k token cache read ~37M; Codex ~32 call (ภาพ 10 + ปฏิเสธ/retry ~21 + แก้ 1); เป้า 15 นาที/2 pack พลาดเพราะ Codex refusal + ต้อง scrape offer 2 รอบ + แก้หลัง STP ดู; Codex weekly % อ่านไม่ได้บนเครื่องนี้
- **งานค้างรอบหน้า (เรียงลำดับ):** (1) [บังคับ ก่อนอย่างอื่น] แก้ Codex ปฏิเสธ image-generation.md (thread แยกกำลังแก้ gen_images.py มีไฟล์ค้างยังไม่ commit ห้ามแตะ); (2) QA ต้องเทียบ "ผลลัพธ์ที่สินค้าทำ" (เส้น ขนาดพับ ปริมาณ) ระหว่างรูป 3 กับ 4 — pre_qa จับไม่ได้ (Kiwi ใบ 4 เส้นหนา/เรียงตรงต่างจากใบ 3 ที่ STP ต้องชี้เอง); (3) เช็คตะกร้า Shopee ในแอปแล้ว manual-done: dish rack 23 ธ.ค. 12:00 และ 26 ธ.ค. ทั้ง 2 โพสต์ (ตั้งผ่าน API ตะกร้าควรขึ้นเอง แต่ STP สุ่มเช็ค); (4) ออกแบบการแจ้งเตือนมือถือใหม่ (ดูหัวข้อ ntfy ข้างล่าง); (5) ข้อเสนอ: fb_post --live เช็ค QA+สต็อกซ้ำก่อนยิง, บล็อก gen ถ้ายังไม่มี OK คำเป็นลายลักษณ์อักษร, ตัดรอบ 21:00 ออก (POST_TIMES เหลือ 12:00/19:30 แล้ว แต่ hook/ref บางที่ยัง 21:00); (6) ใส่คำ callout ของแต่ละใบเข้า prompt ภาพ (ตอนนี้ prompt ไม่รู้ว่าใบนั้นจะมีข้อความอะไร ทำให้ Kiwi ใบ 4 ไม่ตรง ใบ 3); (7) cap token (ยังไม่มีโค้ด ตัวเลขฐานจากตารางข้างบน); (8) วางโครง folder ของ Reels (ปัจจุบัน <pack>/reel-kit/ ในเครื่อง + Drive ผ่าน drive-sync; rclone gdrive token หมดอายุ ต้อง `rclone config reconnect gdrive:`) ใช้ถุงสุญญากาศ (มี -V แล้ว) เป็นตัวอย่าง; (9) pvc-blind 25 ธ.ค. ยัง FAIL validate-queue (reel-caption {LINK_V} ว่าง)
- ข้อสังเกต (ยังไม่แก้): ใบ 3 ของทั้ง 2 pack กล้องกว้างกว่าใบอื่น; ถุงใบ 1 ผ้าห่มวางเรียบร้อย (คำใหม่ "กินที่ทั้งชั้น" ตรงกว่า "เต็มตู้"); Kiwi ไม้ปอกใหญ่เทียบเขียง; `python3` brew 3.15 ไม่มี numpy ใช้ `.venv/bin/python` กับ callout_sets/overlay/pytest (720 passed)
### สถานะ 22 ธ.ค. ~09:20 (flow ใหม่ "OK คำก่อนทำรูป" รันจริงครั้งแรก: 2 pack วันที่ 26 ธ.ค. พร้อมโพสต์ รอ STP ดูรูป)
- pack: 26 ธ.ค. 12:00 ถุงสุญญากาศ+ปั๊มไร้สาย item 57803506279 (output/ready-to-post/2026-12-26_1200-vacuum-bag-ba, ลิงก์ A + -V พร้อม, เป็นตัวทำ Reel) / 19:30 มีดขูดมะละกอ Kiwi 8286772594 (output/ready-to-post/2026-12-26_1930-papaya-slicer-ba; ในรูปใช้ตัวสีฟ้า Pro Slice ไม่มีโลโก้; caption บอกให้เลือกสีฟ้า) caption 3 ไฟล์ lint ผ่าน, validate-queue ผ่านของ 2 pack นี้, `fb_post.py photos` dry-run ผ่าน (ยังไม่ --live)
- ตัดสินแล้ว: คำ 4 บรรทัดของทั้ง 2 pack STP OK (ผ้าห่ม ไม่ใช่ผ้านวม; มะละกอ ไม่ใช่แครอท); บรรทัด 2 ถุง = "ใช้คู่กับปั๊ม" (ไม่อ้างว่าทุกตัวเลือกมีปั๊ม ระบบดึงชื่อตัวเลือกไม่ได้); ราคา/คอม/สต็อก: ถุง 272-1095 คอม 9% สต็อก 6,326 / Kiwi 179-269 คอม 6% สต็อก 196,124 (offer-verify variant 'lowest' ไม่รู้ชื่อ)
- ตัวแรกที่ทิ้ง: ถุงอัดสูญญากาศ 22703136360 = ถุงซีลอาหาร (ไม่ใช่ถุงเก็บผ้า); มีดขูดเส้นผัก 7043101654 สต็อกเหลือ 2 (ทั้งคู่อยู่ output/archive/dropped/); เพิ่ม family `vacuum_storage_bag` ใน config/product_types.json (เดิมชนกับ 'bag' ของกระเป๋าเครื่องสำอาง) + map ห้อง bedroom ใน config/room_plates.json
- ข้อสังเกตภาพ (ยังไม่แก้ หลังใช้ fix รอบเดียวแล้ว): ใบ 3 ของทั้ง 2 pack กล้องกว้างกว่าใบอื่น (pre_qa flag room, ฉากเดียวกัน); ถุง ใบ 1 ผ้าห่มดูเรียบร้อยมากกว่าจะ "เต็มตู้"; Kiwi ใบ 3 รอบแรก gen ออกมาเป็นก๊อปกล่องสินค้า+โลโก้ จึงใช้ v1 (images/archive) แทน; Kiwi ใบ 2/4 ไม้ปอกใหญ่เทียบเขียง
- เวลา+token (ดู output/poc/flow-2026-12-26/poc-log.md): เริ่ม 08:45 pack พร้อม ~09:19 = ~34 นาที (เป้า 15 นาที/2 pack พลาด); STP รอ/ทำเอง ~10 นาที (paste snippet 2 รอบ + ตอบคำ); Claude (tool log) out ~48k token, cache read ~19M; Codex ยิง 31 call สำหรับ 10 รูปที่ต้องการ (ควรเป็น 8-10) Codex weekly % อ่านไม่ได้บนเครื่องนี้ (rollout ล่าสุดที่อ่านได้ 17 ธ.ค. 19%)
- (22 ธ.ค. ~09:30) แก้ callout ตามที่ coordinator ขอ: ลูกศร Kiwi ใบ 1/4 ชี้เส้นแล้ว; overlay.py ระยะบรรทัดเท่ากันทุกข้อความ (จัดตามฐานบรรทัดเดียวกัน ไม่ใช่หัวอักษรสูงสุด); ข้อเสนอถุง ใบ 1/4 'ผ้าห่ม 3 ผืน กินที่ทั้งชั้น' / 'ผ้าห่มเท่าเดิม ชั้นมีที่เหลือ' อยู่ใน ready-to-post/2026-12-26_1200-vacuum-bag-ba/annotated-proposal + callouts-proposal.json (ยังใช้ชุดเดิมจน STP ตอบ; ถ้ารับ ต้องเปลี่ยนบรรทัดแรก caption.txt/reel-caption/shopee-caption + post.json hook + brief hook ให้ตรงกัน)
- **OPEN ITEMS (เรียงตามลำดับ):**
  0. [บังคับ] Codex gen: แก้โค้ดแล้ว (commit 04ab73d + prompt สั่ง cp ไฟล์ไป OUTPUT) แต่ยังไม่พิสูจน์: ต้องรัน scratch 4 รูป path edit-from-1 ให้ผ่าน 4 call/4 รูป (script: scratchpad run_e1.py) ก่อนลบข้อนี้; ทดสอบจริงรอบแรก 1/4 ผ่าน (legacy path)
  1. STP ดูรูป 2 pack (output/poc/flow-2026-12-26/preview-2026-12-26.jpg) แล้ว OK/ขอแก้ -> `fb_post.py photos --package output/ready-to-post/<pack> --live` -> ปักตะกร้า + manual-done; เวลา 12:00 / 19:30 วันที่ 26 ธ.ค.
  2. ข้อเสนอของ coordinator ที่ STP ยังไม่ตอบ: ให้ fb_post --live เช็ค QA+สต็อกซ้ำ, บล็อก gen ถ้ายังไม่มี OK คำเป็นลายลักษณ์อักษร, ตัดรอบ 21:00 ออก
  3. เช็คตะกร้า dish rack (23 ธ.ค. 12:00) ยังค้าง: ปักตะกร้าในแอป FB แล้ว `fb_post.py manual-done --package output/scheduled/2026-12-23_1200-dish-rack-ba`
  4. ถัดไปหลังข้างบน: วางโครง folder ของ Reels (ตอนนี้: Reel kit อยู่ใน <pack>/reel-kit/ ในเครื่อง + Drive ผ่าน drive-sync; rclone gdrive token หมดอายุ ต้อง `rclone config reconnect gdrive:`); ใช้ถุงสุญญากาศ (มี -V แล้ว) เป็นตัวอย่าง
  5. pvc-blind 25 ธ.ค. ยัง FAIL validate-queue (reel-caption {LINK_V} ว่าง แต่ไม่ได้ทำ Reel: ลบ reel-caption ใน pack นั้นหรือสร้างลิงก์ -V)
- สภาพแวดล้อม: `python3` (brew 3.15) ไม่มี numpy/pytest ใช้ `.venv/bin/python` กับ callout_sets/overlay/pytest (713 passed, 2 skipped); callout_sets auto-place ล้มกับ Kiwi ใบ 2/4 (ที่ว่างรอบสินค้าน้อย) ต้องวาง x,y เองใน post.json แล้ว overlay.overlay_package
### แจ้งเตือนมือถือ (ntfy) ปิดอยู่ตั้งแต่ 22 ธ.ค. (STP สั่งพัก) + แบบที่จะทำต่อ
- สวิตช์: scripts/notify.py ปิดเป็นค่าเริ่มต้น (ไม่ส่ง ntfy ไม่ส่ง macOS) ข้อความลง output/notify_log.jsonl; เปิดกลับ = ใส่ `NOTIFY_ENABLED=1` ใน .env; launchd job ยังรันปกติ (ทุก sender ผ่าน notify.notify)
- แบบที่คุยกับ STP (ยังไม่สร้าง ยังไม่อนุมัติสุดท้าย): ข้อความเดียว 08:00 ต่อวัน = งานที่ STP ต้องทำ + โพสต์วันนี้ + คิวไปถึงวันไหน (ไม่มีงานให้ 1 บรรทัด); แตะแล้วเปิดโปรเจกต์ Claude นี้ (ntfy click link; ส่งทดสอบ 1 ข้อความก่อนว่า iPhone เปิดแอป Claude หรือ Safari)
- แจ้งเพิ่มอย่างเดียว: slot โพสต์วันนี้/พรุ่งนี้กำลังจะพลาด; อย่างอื่นลง log; weekly report ปิดไว้จนกว่าจะแก้บั๊ก "0 click"; ไม่ทำปุ่ม action ที่รันคำสั่งบนเครื่อง (security); ข้อความเก่า "ตอบ ok หรือเลขแถว" หลอกเพราะ ntfy ทางเดียว
### สถานะ 22 ธ.ค. ~02:10 (ที่คว่ำจาน 23 ธ.ค. 12:00 สลับเป็นรูป 2-4 ใหม่เสร็จ)
- โพสต์ใหม่ 1396554406882557_122111371449572380 (23 ธ.ค. 12:00, ป้าย AI ติดแล้ว, unpublished); โพสต์ก่อนหน้า ...122111368611572380 ลบแล้ว (ตรวจ id/เวลา/unpublished ก่อนลบ); สำรอง output/.backup/dish-rack-v1new-scheduled
- ค้าง: STP ปักตะกร้าในแอป FB แล้วรัน fb_post.py manual-done --package output/scheduled/2026-12-23_1200-dish-rack-ba
### สถานะ 22 ธ.ค. ~01:50 (สลับโพสต์ที่คว่ำจาน 23 ธ.ค. 12:00 เสร็จ)
- โพสต์ใหม่ 1396554406882557_122111368611572380 (23 ธ.ค. 12:00, ป้าย AI ติดแล้ว, callout A "ล้างจานเสร็จ ยังต้องเช็ดน้ำต่อ"); โพสต์เก่า ...122110910385572380 ลบแล้ว (STP แก้เลย 22 ธ.ค. 01:21; ตรวจ id/เวลา/unpublished ก่อนลบ); pack ใหม่ output/scheduled/2026-12-23_1200-dish-rack-ba; pack เก่าสำรอง output/.backup/dish-rack-old{,-scheduled}
- ค้าง: STP ปักตะกร้าในแอป FB แล้วรัน fb_post.py manual-done --package output/scheduled/2026-12-23_1200-dish-rack-ba
### สถานะ 22 ธ.ค. ~01:25 (สลับโพสต์มู่ลี่ 25 ธ.ค. 12:00 เสร็จ)
- โพสต์ใหม่ 1396554406882557_122111367453572380 (25 ธ.ค. 12:00, ป้าย AI ติดแล้ว, callout A "เปิดก็แดด ปิดก็มืด"); โพสต์เก่า ...122111256273572380 ลบแล้ว (STP OK 22 ธ.ค. 01:20); pack ใหม่อยู่ output/scheduled/2026-12-25_1200-pvc-blind-ba; pack เก่าสำรองที่ output/.backup/ (pvc-blind-old, pvc-blind-old-scheduled)
- ค้าง: STP เช็คตะกร้า Shopee ในแอป FB แล้วรัน fb_post.py manual-done --package output/scheduled/2026-12-25_1200-pvc-blind-ba; reel-caption ยังเป็น {LINK_V} (ไม่มีลิงก์ -V)
- guide: rules/hook-callout-guide.md มี dilemma pattern E, ตัวอย่างมู่ลี่, rejected set 21 ธ.ค., กฎแคปชั่น 3 ช่องทาง, กฎ target/avoid
- callout_sets: ถ้ารูป 2-4 ไม่ align กับใบ 1 ต้องใส่ target เอง; tests 688 passed
### สถานะ 22 ธ.ค. ~00:50 (hook/callout guide ลง pipeline แล้ว, push feat/ba-brief-v2 ตาม STP)
- rules/hook-callout-guide.md โหลดใน stage brief + qa; brief edit-from-1 ต้องมี `hook` (ผ่าน lint, ใบ 1 ใช้ฉากของ hook); callout-options.json ต่อชุดต้องมี hook/rule0/score 0-4 + `recommended`; hook ชุดแนะนำ = brief hook = caption บรรทัดแรก; apply เขียน post.json hook ให้ Reel
- STP: hook/callout ห้ามระบุราคาเป๊ะ ใช้ "หลักร้อย" (callout_lint ตรวจ)
- tests: `.venv/bin/python -m pytest -q` = 687 passed, 2 skipped (unittest discover นับน้อยกว่า อย่าใช้)
- ยังไม่ทำ: ขั้น Reel (เปิดด้วยผลลัพธ์), merge เข้า main (รอ STP OK), brief เก่า edit-from-1 ที่ไม่มี hook จะ fail validate
### OPEN ITEMS (22 ธ.ค. ~00:30, ต่อจากทดสอบ ba-v1 มู่ลี่ PVC; STP: โพสต์แค่รูปก่อน ข้าม Reel/Drive คืนนี้)
- ตั้งเวลาแล้ว 22 ธ.ค. 00:40: 25 ธ.ค. 12:00 มู่ลี่ post 1396554406882557_122111256273572380 / 19:30 เสื่อโยคะ post 1396554406882557_122111257095572380 (ป้าย AI ติดแล้ว; offer-verify variant 'ราคาต่ำสุดของ listing' ราคา 268/109 คอม 10 สต็อกจาก scrape; packs ที่ output/scheduled/2026-12-25_*-ba). caption มู่ลี่ผมเขียนใหม่ให้ตรงรูป (STP ยังไม่เห็น) ลิงก์ใหม่หลัง offer_apply. STP ต้องปักตะกร้าในแอป/Business Suite แล้วรัน fb_post.py manual-done
- Reel kit มู่ลี่พร้อมในเครื่อง: reel-kit/ (1-start มู่ลี่ม้วนบน, 2-end, prompt.txt 10 วิ มีประโยคพูดทดสอบ, shopee-caption, reel-caption ยังมี {LINK_V}); ยังไม่มีลิงก์ -V; ยังไม่ขึ้น Drive
- Drive: rclone gdrive token หมดอายุ (invalid_grant) ต้อง `rclone config reconnect gdrive:` (ตอบ y 2 ข้อ แล้ว STP กด Allow)
- code todo: (1) เช็ค bbox สัดส่วน มู่ลี่ต้องอยู่ในกรอบหน้าต่างใบ 1 + หน้าต่าง/ทีวี (2) gen_images: ใบ 1 gen ใหม่ แล้ว edit ใบ 2-4 จากใบ 1 (ตอนนี้ทำด้วย scratch script) (3) ปิด near_duplicate ใน pre_qa สำหรับ layout edit-จากใบ 1 (4) plate ห้องเลิกใช้ในเทสต์นี้ (STP: ฉากสร้างเองดีกว่า) -> ตัดสินว่าจะเลิกทั้งระบบไหม (5) ดึง offer สดตอนเริ่ม pack (6) เป้าเวลาต่อ pack ~15 นาที
- สาเหตุ Codex ค้าง: codex exec ไม่ปิด stdin; แก้แล้วใน gen_images._run_killable (stdin=DEVNULL, commit 74ab8cb); timeout edit 150 วิ
- merge feat/ba-brief-v2 เข้า main: รอ STP OK (ทดสอบ flow ใหม่ผ่านบางส่วน บทเรียนสัดส่วนข้างบน); ห้าม push เอง
### ทดสอบ flow ba-v1 มู่ลี่ PVC 25 ธ.ค. (21 ธ.ค. ค่ำ)
- hook ที่ STP OK: แดดบ่ายส่องห้องนั่งเล่น โดนทีวี+โซฟา; callout เสนอ: แดดส่องโดน/ทีวีกับโซฟา | มู่ลี่ลายไม้/ติดหน้าต่าง | จับแท่งหมุน/ปรับใบมู่ลี่ | แสงในห้อง/นุ่มลงกว่าเดิม (ผ่าน lint v2; callout_lint อ่านจาก post.json image_callouts แบบ dict ส่วน callouts.json แบบ list ต้องขึ้นบรรทัดใหม่ <=16 ตัว/บรรทัด)
- Codex: weekly 14% -> 17% (~3% ต่อ pack, ~9 call; 5h window 18%); gen 4 ใบรอบแรกล้ม 2-product x3 (~4 นาที) รอบสองผ่าน ~2 นาที; edit ใบ 3/4 timeout 300 วิรอบแรก รอบสอง 39 วิ
- (21 ธ.ค. 23:50) Codex weekly ใช้ 17% -> ~29% (STP อ่าน 71% เหลือ) ใน ~1.5 ชม. หลัง regen 3 รอบ: call ที่ค้าง/timeout ก็กิน quota; image_gen ค้างเป็นช่วงๆ (22:50, 23:10, 23:20) ไม่มี 429 ใน log; EDIT_TIMEOUT_S ลดเป็น 150 วิแล้ว
- บทเรียนสัดส่วน: ตัวเลข cm ใน prompt ไม่ได้ผล ใช้ความสัมพันธ์ในภาพ (มู่ลี่พอดีกรอบหน้าต่าง) + gen ใบ 1 (ฉากไม่ใช้ plate) แล้ว edit ใบ 2-4 จากใบ 1; ฉากสร้างใหม่ผ่านดีกว่า plate+edit; pre_qa near_duplicate ใช้ไม่ได้กับ layout ที่เปลี่ยนแค่ในกรอบหน้าต่าง (ยังไม่เพิ่มเช็ค bbox)
- รูปชุดล่าสุด: output/previews/pvc-blind-ba-v4.jpg (รอ STP OK สัดส่วน + แก้ callout ใบ 1 เป็น พื้นกับโซฟา)
- ผล (รอบแรก): ใบ 1,2 ตรงกัน; ใบ 3 กรอบกล้องขยับ มือโผล่แค่ขอบ; ใบ 4 near_duplicate กับใบ 2 -> รอ STP เลือก A regen 3-4 / B ใช้ชุดนี้
- รูปเก่าอยู่ images/_old; gen ต้อง bypass offer_problems (ยังไม่ offer-verify); ยังไม่ merge feat/ba-brief-v2 เข้า main (รอผลทดสอบ + ถาม STP)
### สถานะ 21 ธ.ค. (code phases 2-7 เสร็จบน feat/ba-brief-v2, ยังไม่ push, 668 tests ผ่าน)
- size lock: brief ba-v1 ต้องมี size_lock.product/anchor (+ action_direction ถ้าทำ Reel); pre_qa เช็ค scene drift ใบ 1 vs 4 (ค่า calibrate จาก pack จริง)
- slot 19:30 รับแล้วใน fb_post/doctor/lifecycle (นับเป็น slot เย็นแทน 21:00)
- callout lint v2: scripts/callout_lint.py + config/callout_words.json (pack เก่าที่ตั้งเวลาแล้วไม่ผ่านเกณฑ์ใหม่ ไม่ได้แตะ)
- pack ใหม่จาก prepare = ba-v1 เป็นค่าเริ่มต้น (config/settings.toml [pack]); caption lint v9; reel-prompt.md (before-after-v1); drive-sync โครงใหม่
- ต่อไป: ทดสอบ flow ใหม่ 1 pack (เสนอ มู่ลี่ PVC 25 ธ.ค.) และจด Codex % ก่อน/หลัง + จำนวน retry ต่อรูป; ยังไม่ทำ: crop-sim safe-zone มือถือ, ตัวนับ regen 2 รอบ/ชุด, measurement แยก layout
### สถานะ 21 ธ.ค. ~02:15 ICT (24-25 ธ.ค. packs; STP เลือก 1-4 จาก shortlist)
- ตั้งเวลาแล้ว (STP OK callout ที่ STP เขียนเอง): 24 ธ.ค. 12:00 ตะกร้าผ้า post 1396554406882557_122111001315572380 / 21:00 ก้านไม้หอม 1396554406882557_122111001879572380 (output/scheduled/2026-12-24_*-ba, ป้าย AI ติดแล้ว, offer-verify variant = 'ราคาต่ำสุดของ listing' เพราะ API ไม่ส่งชื่อ model; stock 480/4827 จาก scrape). STP ย้ายรอบ 21:00 เป็น 19:30 เอง + ปักตะกร้าในแอปแล้วรัน fb_post.py manual-done ถ้าต้องการ
- 25 ธ.ค. 12:00 มู่ลี่ PVC (-V Reel; ขาด 3-in-use ยัง gen ไม่ผ่าน, 1/2/4 ได้แล้ว) / 21:00 เสื่อโยคะ TRAILTOP (รูป 4 ใบครบ): ทำที่ output/research/01-scrapes/prepare-2026-12-25/*, ยังไม่ QA/callout/ย้ายเข้า packs-ba; callouts.json + caption.txt เขียนแล้ว (ผ่าน lint); งบ weekly 18% (เป้า 10%) หยุดไว้ก่อน
- ทุก pack ยังไม่ offer-verify (ต้องชื่อ variant + stock + คอมสด; gen_images ถูก bypass gate offer_problems ด้วย scratch script) ต้องทำก่อนตั้งเวลา; ลิงก์ A apply แล้ว; ลิงก์ -V มู่ลี่ยังไม่สร้าง
- product_type ตั้งมือ: reed_diffuser, window_blind (prepare ทิ้งว่าง/สลับ slot); 25 ธ.ค. ตั้งชื่อ pack dir ตอนย้าย
- บทเรียน: ก้านไม้หอมต้อง edit ผลลัพธ์จากรูปปัญหา (ไม่ใช่จากรูปสินค้า) props ถึงตรงกัน; codex edit ใช้ timeout 300 วิ ได้ผลเร็วกว่า 900
- ต้องทำก่อนวันที่ 25: gen 3-in-use มู่ลี่ (retry 1), QA สัดส่วน, callout, offer-verify, ลิงก์ -V + Reel (ม่าน/มู่ลี่ ไม่มีมือ ใบเปิด-ปิด)
- Reel ม่านโพสต์มือ 21 ธ.ค. 01:20; ไม่มี Reel 3M; Flow start/end = 8 วินาทีคงที่ -> ขยายเป็น 12 วินาทีด้วย hold-extend ในเครื่อง
- Shopee click export 11-18 ธ.ค. ~26 คลิกจริง (before/after ~2/โพสต์, Reels รวม 2, ออเดอร์ 0); insights script แสดง 0 click (บั๊กนับ แก้วันศุกร์); โค้ดรับเฉพาะ 12:00/21:00 (STP ตั้ง 19:30 เอง)
- ยังไม่ commit/push
### สถานะ 21 ธ.ค. 00:50 ICT (ตั้งเวลาครบ 6 โพสต์ ทั้งหมดมีป้าย AI)
- 21 ธ.ค. 12:00 3M / 21:00 ผ้าไมโครไฟเบอร์; 22 ธ.ค. 12:00 ผ้าม่านกันแสง / 21:00 GrePower; 23 ธ.ค. 12:00 ที่คว่ำจาน Double Lock / 21:00 กล่อง BetterWare (packs ที่ output/scheduled/*-ba)
- fb_post.py รับรูปแค่ 12:00/21:00 และอ่านเวลาจากชื่อโฟลเดอร์ (YYYY-MM-DD_HHMM-*); 19:30 ถูกปฏิเสธ -> STP จะแก้เอง
- ยังไม่ทำ: Reel kit ม่าน (มีลิงก์ -V แล้ว) / Reel 3M ใน output/packs-ba/2026-12-21_1200-3m-adhesive-remover/reel-kit (ขึ้น Drive แล้ว)
- ไม่ commit/push งานรอบนี้ (output/ ไม่เข้า git ส่วนใหญ่); สคริปต์ gen ชั่วคราวอยู่ใน scratchpad (ไม่เก็บ)
### สถานะ 21 ธ.ค. 00:20 ICT
- ตั้งเวลา FB แล้ว: 21 ธ.ค. 12:00 3M (output/scheduled/2026-12-21_1200-3m-adhesive-remover-ba) / 22 ธ.ค. 12:00 ผ้าม่านกันแสง (output/scheduled/2026-12-22_1200-blackout-curtain-ba) ทั้งคู่มีป้าย AI; ลิงก์ -V ม่านพร้อม ยังไม่ทำ Reel kit ม่าน
- 22 ธ.ค. 19:30 GrePower: pack output/packs-ba/2026-12-22_1930-grepower รูป+callout+caption พร้อม รอ STP OK preview (STP ติสัดส่วน ยังไม่ระบุใบ) ยังไม่ตั้งเวลา
- 21 ธ.ค. 19:30: ตัด Cleamix ทิ้ง (ทำยาก); รอ STP เลือกสินค้าใหม่จาก 3 ตัว: ผ้าไมโครไฟเบอร์ 3D 10522988378 (แนะนำ) / ที่คว่ำจาน Double Lock 924122007 / กล่องพลาสติกฝาสไลด์ 3946623411 ยังไม่สร้างลิงก์
- บทเรียนรูป: สัดส่วนต้องเทียบของจริงในฉาก (โหล 10 ซม. กระป๋อง 13 ซม.) กล้องเดียวกันทุกใบ gen ฐาน 4-result ก่อนแล้ว edit; codex ค้างได้ ใส่ timeout 5 นาที+retry; ไม่ต้องมือเว้นแต่จำเป็น; ผู้ถูก STP ติแปลก: มือถือกระป๋อง/ฉีด
### สถานะ 18 ธ.ค. 20:00 ICT (หยุดตาม STP)
- ชุด 21 ธ.ค. ทำแล้วใน output/packs-ba/2026-12-21_1200-3m-adhesive-remover และ 2026-12-21_1930-cleamix (รูป 4 ใบ + callout + caption v9 ผ่าน lint, Reel kit 3M ใน reel-kit/, รูปขึ้น Drive แล้ว) แต่ STP ปฏิเสธ: สินค้า/layout ยังไม่สมส่วน (แก้ 1 รอบแล้วยังเพี้ยน) ยังไม่ตั้งเวลา
- 22 ธ.ค. ยังไม่ทำ: ถุงสูญญากาศ 22703136360 เป็นถุงซีลอาหาร (ใหญ่สุด 32x45 ซม.) ไม่ตรงเรื่องเล่าผ้าห่ม รอ STP เลือก A ซีลอาหาร / B สลับสินค้า; GrePower ยังไม่เริ่ม
- ไม่ commit/push; ห้าม gen เพิ่มจนกว่า STP สั่ง; งบ weekly ใกล้เป้า 10%
### งานค้าง 21-22 ธ.ค. (18 ธ.ค. 19:35 ICT) -- ทำมือสไตล์ before/after เหมือน 19-20 ธ.ค. (ดู output/packs-ba/2026-12-19_2100-makeup-bag)
- STP อนุมัติสินค้า (หลัง scrape 3 รอบ; กรองด้วย gate เดิม + แก้ปัญหา + Reel ง่าย; งบ weekly ~10% ต้องประหยัด):
  - 21 ธ.ค. 12:00 -V: 3M สเปรย์ขจัดคราบกาว item 4983910270 (shop 257832924) / 19:30: Cleamix ผงขจัดคราบเสื้อ 55200095037 (shop 1622826850)
  - 22 ธ.ค. 12:00 -V: ถุงสูญญากาศ 22703136360 (shop 778054145, ต้องมีรูปเริ่ม Reel แยก) / 19:30: GrePower ผงล้างเครื่องซักผ้า 26966199836 (shop 1393109033)
  - Reel -V 20:30 เฉพาะ 3M กับถุงสูญญากาศ
- pack อยู่ output/research/01-scrapes/prepare-2026-12-21/ และ prepare-2026-12-22/ (4 ตัวนี้ + pack spare ที่ auto-prepare สร้างไว้เดิม ม่าน/เสื้อหมา/ไฟโซล่า/ไม้ค้ำ ไม่ใช้)
- ลิงก์ A และ V สร้างแล้ว apply แล้ว (offer_apply ok; ไม่มี A/B split แล้ว ใช้ A ตัวเดียว)
- ยังไม่ได้: offer-verify (หลักฐาน offer สด; scrape วันนี้มี stock/คอม ราคา: 3M 195 คอม7 stock797 / Cleamix 105-295 คอม9 / GrePower 104-254 คอม7 / ถุงสูญญากาศ 115-455 คอม11 แต่ไม่รู้ชื่อ variant ต้องหาจาก offer list ไม่ถาม STP ถ้าดึงได้)
- เรื่องเล่าที่ STP OK: 3M = โหลแก้วติดกาวสติ๊กเกอร์ > ฉีดเช็ค > โหลใสเรียงชั้น; Cleamix = เสื้อนักเรียนขาวคอ/ใต้แขนเหลือง > แช่กะละมัง > ขาวบนไม้แขวน; ถุงสูญญากาศ = ผ้าห่มล้นตู้ > ดูดลมด้วยเครื่องดูดฝุ่น > ถุงแบนเหลือที่ว่างครึ่งตู้; GrePower = ขอบถังเครื่องซักผ้าคราบดำ > เทผงปั่น > ถังเงาสะอาด
- ขั้นถัดไป: caption v9 (ห้าม ร้านระบุ/ร้านบอก/ร้านว่า) + brief ba-v1 + gen รูป 4 ใบต่อชุด (ปัญหา>สินค้า>ใช้>ผล ฉากเดียวกัน แก้ปัญหา/ผลจากรูปของชุดเอง) + callout เรื่องเดียวกันแบบเพื่อนเล่า + QA รอบเดียว + preview ให้ STP ก่อนตั้งเวลา; ตั้งเวลาด้วย fb_post.py จาก main พร้อมป้าย AI; ห้าม push; main มี local merge ที่ยังไม่ push ห้าม rewrite history
- บทเรียน: ก่อน pbcopy snippet ที่มีภาษาไทยต้องแปลงเป็น \\u escape (Mac ไม่มี LANG ทำภาษาไทยเพี้ยน) ใช้ไฟล์ *-ascii.js ใน output/.handoff/ และ pbcopy ด้วย LC_ALL=en_US.UTF-8

### สถานะ (15 ธ.ค.)
- ตั้งเวลาบน FB แล้วถึง 20 ธ.ค.: 19 ธ.ค. 12:00 ไฟม่านดาว (Reels pick, -V) / 21:00 กระเป๋าเครื่องสำอาง; 20 ธ.ค. 12:00 ขวดน้ำ 4L (B, -V) / 21:00 MOMOVIDA ของเล่นหมา (A)
- Pack ที่ตั้งเวลาแล้วอยู่ `output/scheduled/`; รูป text-free sync ขึ้น Drive `stp-picks-flow` (Reels เสร็จแล้วย้ายไป `_done/`)
- Spare: cat plush, pet harness, plant stake
- Reels: XF36 15 ธ.ค., roller-blind 16, wall-shelf 17 (-V ทั้งหมด); STP ลองเพิ่มเพลง FB เองใน Business Suite
- ไฟโซล่า 18 ธ.ค. 21:00 สต็อก ~150 เช็คสดก่อนโพสต์ (ต้องผ่าน session Shopee)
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
<!-- MANUAL:END -->
