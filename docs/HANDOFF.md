# HANDOFF — สถานะล่าสุดสำหรับ session ใหม่

> generated 2026-12-18T19:32+07:00 โดย `python3 scripts/pipeline.py handoff`
> session ใหม่: อ่านไฟล์นี้ก่อน แล้วค่อยอ่าน `rules/core.md` + ไฟล์ stage ที่จะทำ

## AUTO (จาก script)

### Git
- branch: `feat/ba-brief-v2`
- uncommitted:
```
 M data/ab_state.json
```
- unpushed: (none/unknown)
- recent commits:
```
efcf61f feat: gen_images two-wave generation for ba-v1 (edit from wave 1 base, per-kind timeout)
e114c78 feat: brief v2 validate/render for ba-v1 layout (problem/product/in_use/result, edit prompts)
2bf479a test: make test_render_empty independent of real shortlist
```

### Pipeline status
```
=== Pack Plan (ใครต้องลงมือ + คำสั่ง) ===
  batch: sub_id_link=1, ref_512=9, offer_live=4 (รวม 14 pack)
  [STP] shortlist 2026-12-15 รอเลือกเลข -> python3 scripts/candidate_grid.py output/.handoff/shortlist-2026-12-15.json
  [STP] shortlist 2026-12-21 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-21.png
  [STP] shortlist 2026-12-22 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-22.png
  [STP] shortlist 2026-12-23 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-23.png
  [STP] shortlist 2026-12-24 รอเลือกเลข -> open output/.handoff/shortlist-2026-12-24.png
  [STP] 23518919682-โฟมแท่งปักดอกไม้-โฟมทำช่อดอกไม้-แท่งโฟม-: ต้องมี link A/B + offer สด
      $ python3 scripts/offer_snippet.py --packs   # แล้ว pbcopy < ไฟล์ที่พิมพ์ → paste ใน Console → python3 scripts/offer_apply.py
  [STP] 40022904218-โปรคู่ผิวสวย--กลูต้าซากุระพีช1ห่อ+-คอลลา: รูป listing โหลดไม่ได้
      $ python3 scripts/pipeline.py prepare --help
  [STP] 25685506465-(สินค้ามาใหม่)-ผ้าม่านblack-out-กันแสงกั: รูป listing โหลดไม่ได้
      $ python3 scripts/pipeline.py prepare --help
  [STP] 28809654390-เสื้อรัดอก-พร้อมสายจูง-สายจูง-สายจูงสัตว: รูป listing โหลดไม่ได้
      $ python3 scripts/pipeline.py prepare --help
  [STP] 4983910270-3m-สเปรย์ขจัดคราบกาว-ลอกคราบกาว-52.5g-|-: offer evidence ยังไม่ผ่าน
      $ python3 scripts/offer_snippet.py --packs   # ถ้า offer_apply บอก manual ให้รัน offer-verify ตามที่พิมพ์
  [STP] 55200095037-cleamix-ผงขจัดคราบ-ขจัดคราบเสื้อผ้าฝังแน: offer evidence ยังไม่ผ่าน
      $ python3 scripts/offer_snippet.py --packs   # ถ้า offer_apply บอก manual ให้รัน offer-verify ตามที่พิมพ์
  [STP] 22703136360-🍭ถุงอัดสูญญากาศ🍭16x24-17x25-18x25-20x25-: offer evidence ยังไม่ผ่าน
      $ python3 scripts/offer_snippet.py --packs   # ถ้า offer_apply บอก manual ให้รัน offer-verify ตามที่พิมพ์
  [STP] 26966199836-grepower-ผงล้างเครื่องซักผ้า-125g*3ถุง-ล: offer evidence ยังไม่ผ่าน
      $ python3 scripts/offer_snippet.py --packs   # ถ้า offer_apply บอก manual ให้รัน offer-verify ตามที่พิมพ์
  [STP] 40360332677-ไฟตาข่ายแสงอาทิตย์ขนาด-3mx2m,-ไฟแสงอาทิต: รูป listing โหลดไม่ได้
      $ python3 scripts/pipeline.py prepare --help
... (+75 lines, run the command for full output)
```

> queue/run-log: รัน `pipeline.py queue` / `pipeline.py run-log` เอง (ไม่ใส่ที่นี่เพื่อลด token)

## MANUAL (Claude session ที่ปิดงานเป็นคนกรอก)

<!-- MANUAL:START -->
### สถานะ 22 ธ.ค. ~02:00 (ที่คว่ำจาน 23 ธ.ค. 12:00: รูป 2-4 ใหม่จาก arrow fix รอยิง FB)
- pack output/scheduled/2026-12-23_1200-dish-rack-ba: post.json callout ใหม่ (ใบ 2 บรรทัดเดียว font_scale 0.7 ใต้สินค้า, ใบ 3 ข้อความใต้ชั้น, ใบ 4 font_scale 0.9), annotated/ เรนเดอร์แล้ว, ใบ 1 คงไฟล์เดิมในโพสต์; สำรอง output/.backup/dish-rack-v1new-scheduled
- ยังไม่ได้ยิง FB: โพสต์ปัจจุบัน 1396554406882557_122111368611572380 (23 ธ.ค. 12:00) ยังอยู่ ต้องรัน fb_post.py photos --replaces <id นี้> --live แล้วลบโพสต์เก่าหลังตรวจ id/เวลา/unpublished (output/scheduled/2026-12-23_1200-dish-rack-ba-OLD เป็นตัวช่วย --replaces ต้องลบทิ้งหลังเสร็จ)
### สถานะ 22 ธ.ค. ~02:30 (ปิดงาน caption lint + เก็บกวาดกฎ; commit บน feat/ba-brief-v2 ยังไม่ push)
- เสร็จแล้ว: caption lint FB ไม่บังคับ "เลยลอง...ตัวนี้"/"...เดิม...แต่..." (เช็คบรรทัดแรก = hook ใน brief.json, ราคาเป๊ะ, ร้านระบุ); `scripts/reel_caption.py` (format + lint reel-caption/shopee-caption, build ร่าง); `doctor` FAIL pack ที่ตั้งใจทำ Reel แต่ยังมี {LINK_V}/-V ว่าง; callout lint นับความกว้างไม่รวมสระ/วรรณยุกต์ (ยังต้องเช็ดน้ำต่อ = 12); ลบ prewrite; rules ตามของจริง (19:30, Reel 20:30, ไม่มี A/B, brief ก่อน caption, caption 3 ไฟล์); guide แยก examples (brief + qa โหลดทั้งคู่, caption โหลดแค่ guide)
- slot โค้ด: POST_TIMES = 12:00/19:30 (doctor, fb_post, pipeline, auto_tune, candidate_grid, lifecycle), Reel 20:30 (reel_watch, fb_post, vss); pack เก่า _2100 ยังผ่าน (ALLOWED_TIMES + horizon alias); weekly_report เทียบ Reel 22:00 สำหรับ pack ก่อน 22 ธ.ค.; ไม่บังคับ A 1 + B 1 ต่อวันแล้ว
- launchd: mark-published ที่ติดตั้งบน Mac รัน 12:15, 19:45, 21:15 อยู่แล้ว (21:15 คงไว้สำหรับ pack _2100 เก่า) repo plist ตรงกับที่ติดตั้งแล้ว ไม่ต้อง reload; อย่ารัน install_launchd.sh ทั้งชุดถ้าไม่จำเป็น (จะเพิ่ม job reel-watch/weekly-links ที่ยังไม่ได้ติดตั้ง)
- ค้าง (โค้ดที่ยังผูกลำดับ/ของเก่า รอ STP ตัดสิน):
  - auto_gen.py + prepare_assets.queue_state + pack_status: ยังบังคับ caption ก่อน brief ก่อน gen (CAPTION_BRIEF_PROMPT, CLAUDE.md บรรทัด auto-prepare 19:35) ขัดกับลำดับใหม่ (brief > รูป > QA > callout > caption) ต้องย้าย caption ไปหลัง QA
  - room plate: scripts/room_plates.py, room_check.py, config/room_plates.json, assets/rooms; brief.py, pre_qa, prepare_assets, gen_images, stage_rules ยังเรียก (layout legacy); ลบได้เมื่อ STP ยืนยันเลิก layout legacy
  - A/B: ab_variant.py, assign_variant ใน pipeline (Sub ID ช่อง 5 ของ pack ใหม่), offer_snippet, report ย้อนหลังที่อ่าน variant ต้องเก็บ parse_variant; ลบ assign/ab-report ได้ถ้าตัดสินใจช่อง 5 ของ Sub ID
  - pack 25 ธ.ค. 12:00 มู่ลี่: reel-caption มี {LINK_V} และบรรทัดแรกไม่ตรง hook FB; doctor จะ FAIL จนกว่าจะมีลิงก์ -V
- ลูกศร (commit 5d201ec): callout ใน post.json รับ `font_scale`; pack เก่าที่ตั้ง x,y มือไว้อาจ fail callout lint ใหม่ (เช็คก่อน re-render); ที่คว่ำจานฉบับแก้เรนเดอร์แล้วแต่อยู่ใน scratchpad ของ thread ลูกศรเท่านั้น ต้องใส่ callout ลง post.json ของ pack ก่อน re-render
- ค้างฝั่ง STP: เช็คตะกร้า Shopee ของมู่ลี่ 25 ธ.ค. 12:00 และที่คว่ำจาน 23 ธ.ค. 12:00 ในแอป FB แล้ว `fb_post.py manual-done --package <pack>`
- ที่คว่ำจาน 23 ธ.ค. รูป 2: ข้อความทับสินค้า; thread "Fix wonky callout arrows" เรนเดอร์ฉบับแก้ แต่ก่อนแทนโพสต์จริงต้องรอ STP และทำก่อน 23 ธ.ค. 12:00
- Reel มู่ลี่: ต้องมีลิงก์ -V (offer_snippet.py --videos) และ rclone gdrive ต้อง reconnect (`rclone config reconnect gdrive:`)
- พักไว้ ไม่กระทบโพสต์: Reel แบบเปิดด้วยผลลัพธ์, merge main (รอ STP OK), สถิติคลิก FB ที่ขึ้น 0
- เสนอ STP แล้ว ยังไม่อนุมัติ: การ์ดเรื่องแบบข้อความล้วน (ฉากรูป 1 + callout 4 บรรทัด) ให้ STP OK ก่อน gen รูปใดๆ; ตัดสินค้าที่เรื่องไม่จบใน 1 ประโยค; แก้อัตโนมัติสูงสุด 1 รอบแล้วสลับสินค้า; ทดสอบกับ 2 pack ของ 26 ธ.ค. จับเวลาทุกขั้น เป้า 15 นาที/2 pack, STP ตอบ 2 ครั้ง, ไม่มี rework
- push: รอ STP บอก (ห้าม push เอง)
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

### ทดสอบ flow ba-v1 รอบ 2: เสื่อโยคะ 25 ธ.ค. 19:30 (21-22 ธ.ค. ดึก)
- ภาพ: ใบ 1 gen สด (ไม่มี plate/ref) แล้ว edit 2-4 ใบ 3 มือเพี้ยน 2 รอบ -> edit จากใบ 4 ให้เหลือมือขวาข้างเดียวตัดแขนที่ขอบภาพ; ใบ 4 edit ให้มีคนนั่งยืดเส้นหันหลัง (STP: เรื่องต้องเป็นออกกำลังกาย)
- callout ที่ STP เลือก (แบบ 1): อยากยืดเส้น/แต่พื้นแข็ง | เสื่อโยคะหนา/พื้นกันลื่น | คลี่ออก/ปูได้เลย | มุมเดิม/ออกกำลังกายได้ (ใบ 3 ย่อจาก "ปูหน้าโซฟาได้เลย" ให้ไม่ทับ roll) overlay แล้ว; caption v9 เล่าเรื่องออกกำลังกายที่บ้าน ผ่าน lint
- Codex: ทั้งหมด ~9 call; call แรกค้าง 170 วิเพราะไม่ปิด stdin -> ต้องใส่ </dev/null ใน gen_images.py (ยังไม่ได้แก้); ใบ 4 ล้มครั้งเดียว (codex ไปค้นไฟล์ แทนที่จะ gen) บอก "use the image_gen tool directly"
- เวลา: gen 4 ใบ ~3 นาที + regen ใบ 3 x2 ~1.2 นาที + ใบ 4 คน ~40 วิ; ส่วนที่กินเวลาจริงคือวนแก้ตามคำติ STP และวาง callout ให้ไม่ทับสินค้า (overlay ลอง 3 รอบ)
- ที่เหลือ: STP OK รูป -> offer-verify + ลิงก์ -V + ตั้งเวลา; ไฟล์ preview output/previews/yoga-ba-annotated.jpg
- STP 21 ธ.ค. ดึก: โพสต์แค่รูปก่อน (ยังไม่ทำ Reel); STP OK ชุด annotated เสื่อโยคะแล้ว
- งานที่เหลือเสื่อโยคะ (25 ธ.ค. 19:30): (1) STP วาง snippet offer ใน Shopee Affiliate แล้วรัน offer_apply (ครอบคลุมเสื่อโยคะ) (2) offer-verify ชื่อ variant + stock + คอมสด (3) ย้ายเข้า packs-ba ตั้งชื่อ pack dir (4) ตั้งเวลาพร้อมป้าย AI (ห้าม push เอง ถาม STP) (5) ลิงก์ -V/Reel ยังไม่ต้องทำ
- งานโค้ดที่ควรทำต่อ: script รอบเดียว gen ใบ 1 แล้ว edit 2-4 ขนาน + retry เมื่อ FAIL; prompt ใบ 4 แบบมีคนทำกิจกรรมสำหรับสินค้ากลุ่ม lifestyle; callout วางตำแหน่งอัตโนมัติไม่ให้ทับสินค้า/มือ (ใช้เวลาแก้หลายรอบ); เช็คขนาดมือเทียบสินค้าก่อนส่ง STP
