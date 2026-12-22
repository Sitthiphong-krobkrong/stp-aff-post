# QA / Overlay / Package

## QA

- `python3 scripts/pipeline.py qa --source <dir> --check-only` (0 AI tokens) — ถ้า `ok=false` แก้ตาม `failed_checks` ก่อน
- ผ่านแล้วค่อยทำ AI visual QA: อ่าน `combined-preview.png` (สร้างด้วย `scripts/combined_preview.py`) 1 call
  เปิดรูปรายตัวเฉพาะเมื่อพบ issue ใน combined-preview
- **ห้ามสร้าง `combined-preview-with-callouts.png`** เด็ดขาด
- test assembly: ใช้ `--output output/research/image-tests/<test-name>` เท่านั้น

## คำสั่งเดียวหลังได้ brief (แผนลด token ข้อ 3, 4)

- `.venv/bin/python scripts/pipeline.py build-pack <pack...>`: caption lint > gen ใบที่ขาด > pre_qa > callout > dry-run > preview แผ่นเดียว;
  ไม่ยิง FB; ผลไม่เกิน 15 บรรทัด รายละเอียดใน log ที่พิมพ์ให้
- ต้องมีก่อน: `caption.txt`, `image-generation.md`, offer evidence และ callout (`callout-options.json` ที่มี `recommended` ใช้คำที่ STP OK
  หรือ `post.json image_callouts`); pack ที่ตั้งเวลาแล้วคำสั่งจะไม่แตะ
- `--no-gen` = ห้ามเรียก Codex
- pre_qa flag ใน build-pack = หยุด + พิมพ์แผ่นรูปกับเหตุผล ไม่ gen ใหม่เอง (ต่างจาก auto_gen): ดูแล้วรับได้ = `--accept-pre-qa`;
  ไม่รับ = ย้ายใบนั้นเข้า `images/archive/` แล้วรัน build-pack ใหม่ (gen เฉพาะใบที่ขาด)
- ดูรูปครั้งเดียวต่อ pack: ดูแผ่นรวม 4 ใบ เปิดใบเต็มเฉพาะใบที่สงสัย
  checklist: ฉาก/กล้องเดียวกัน, จำนวนของเท่ากัน, คำตรงกับภาพ, ผลลัพธ์รูป 3 = รูป 4 (เส้น รอยพับ ปริมาณ), ลูกศรชี้ถูก, ข้อความไม่ทับสินค้า

## Overlay

- หลัง QA ผ่าน: เขียน `image_callouts` ใน `post.json` → `scripts/overlay.py --package <dir>`
  → `image_paths` ชี้ไปที่ `annotated/` (upload annotated/ ขึ้น Facebook)
- callout: 1 ตัวต่อรูป, 2–6 กลุ่มคำ, ภาษาไทย casual, ตำแหน่ง `x`/`y` ใน [0,1]
- **สไตล์ default (STP 2026-12-11): ลูกศรชี้** — ใส่ `"style": "arrow"`, `tx`/`ty` (จุดที่ลูกศรชี้, 0-1), ข้อความ 2 บรรทัดคั่นด้วย `\n`
  ตัวขาว + เงานุ่ม ฟอนต์ Mali; วางข้อความบนผนัง/พื้นว่าง **ไม่ทับสินค้า**; ปลายลูกศรต้องอยู่ที่ของที่พูดถึงจริง;
  `"bend": -1` พลิกด้านโค้ง; ตรวจดูรูปทีละใบว่าเส้นไม่ทับตัวหนังสือ (กรอบ pill เดิมยังใช้ได้ถ้าไม่ใส่ style)
- font: Sriracha-Regular; style: pill ขาวกึ่งโปร่งใส มุมมน text สีเข้ม

## Package schema (prepare สร้าง skeleton ให้แล้ว)

| Field | ค่า | หมายเหตุ |
|---|---|---|
| `package_type` | `"production_qa_pending"` | สำหรับ package สินค้าจริงระหว่าง QA |
| `publish_allowed` | `false` | บังคับ; STP ควบคุมผ่าน Facebook |
| `caption` | ข้อความเดียวกับ `caption.txt` | `lint-caption --sync` เขียนให้ |
| `product_name` | ต้องตรงกับ `product.json` | copy ตรงๆ ไม่ตัดหรือเพิ่ม |
| `image_paths` | `["annotated/01-hero.png", ...]` | canonical names เสมอ |
| `image_callouts` | keys: `01-hero.png`, `02-close-up.png`, `03-wide-angle.png`, `04-context.png` | ตรงกับ image_paths |
| `listing_reference_img_path` | `"original/ref-512.webp"` | required; .webp เสมอ |
| `listing_reference_img_url` | URL จาก susercontent | required |

## File routing (edge cases)

- package รอ QA ภาพ/variant: `output/research/03-qa-pending/YYYY-MM-dd_HHmm-<product>/` — ห้ามส่ง STP ตั้งเวลา
- งานทดลองภาพ: `output/research/image-tests/`
- รวมรูปใหม่ + caption + affiliate link; ตรวจ item/sub ID ซ้ำก่อนเข้า `ready-to-post/`

## Composition gate (STP 2026-12-12)
- ก่อนส่ง review sheet ต้องผ่านเกณฑ์จัดวางสมดุล/ไม่มีโลโก้แบรนด์/callout ไม่ชิดไม่ทับสินค้า (ดู stp-qa-review skill) ไม่ผ่านให้ gen ใหม่เอง ไม่ส่ง STP
- ห้ามหยิบสินค้าโชว์/เรียงรองเท้าหลายคู่ (config/veto.json keywords)

## pre-QA (script) ก่อน visual QA
- `python3 scripts/pre_qa.py --package <dir>` (0 token): size/ภาพเปล่า/exposure/near-duplicate/hero+close-up อยู่กลางภาพ/room-check -> เขียน `pre-qa.json`
- ติด flag = ย้ายใบนั้นเข้า `generated/archive/` แล้ว gen ใหม่ ไม่ต้องให้ Claude ดู; ตรวจโลโก้แบรนด์ด้วย script ไม่ได้ ยังต้องดูตาใน visual QA
- pack gen_mode edit-from-1: pre_qa ปิด near_duplicate (ทุกใบฉากเดียวกันโดยตั้งใจ) และเช็คส่วนที่เปลี่ยนของ 2-product/4-result เทียบ 1-problem ต้องอยู่ใน `brief.json edit_region` (box [x0,y0,x1,y1] 0..1 เช่น หน้าต่าง + จุดแสงบนโซฟา; flag `edit_outside_region`); ไม่ใส่ edit_region = เตือน `edit_wide_warn` เมื่อเปลี่ยนเกิน 45% ของภาพ; ใส่ edit_region ตอนเขียน brief
- visual QA checklist ขนาดมือ/คน (ทุก pack ba-v1, ก่อนส่ง STP): (1) มือเล็ก/ใหญ่ผิดเมื่อเทียบสินค้า (กำลังจับของจริงขนาดเท่านี้ได้ไหม) (2) นิ้วครบ 5 ท่าทางกำถูก (3) สินค้าเทียบหน้าต่าง/เฟอร์นิเจอร์ตามสัดส่วนจริงเหมือนใบ 1 (4) กล้อง/ระยะ/แสงเท่าใบ 1; ข้อใดไม่ผ่าน = regen ใบนั้นเอง ไม่ส่ง STP
- brief ล็อกค่าเริ่มต้น: สินค้ากลางภาพ, ไม่มีโลโก้/ตัวอักษรเพิ่ม, 1 ชิ้น (`"multi_item": true` ใน brief.json เฉพาะสินค้าเป็นเซ็ตจริง)


## CALLOUT RULE v2 (pack ba-v1)
- ข้อความ = บรรยายสิ่งที่เห็นในรูปตรงๆ 4-7 คำ (~10-28 ตัวอักษร, <=2 บรรทัด, <=16 ตัว/บรรทัด) ไม่มีคำเสริม ไม่แต่งปัญหาที่ไม่มีในรูป ไม่ขึ้นต้น "เลย"
- `python3 scripts/callout_lint.py <pack>` ต้องผ่านก่อน overlay (รวมอยู่ใน check-pack); คำต้องห้ามเติมที่ config/callout_words.json
- ขั้นเดียว (pack ba-v1): เขียน `callout-options.json` 3 ชุดเต็ม (ชุด A/B/C) (4 ใบ/ชุด ตามตัวอย่างข้างล่าง) แล้ว `python3 scripts/callout_sets.py --package <dir>` -> lint ทุกชุด + วางลูกศรอัตโนมัติ (ปลายชี้ส่วนที่เปลี่ยนจากใบ 1 = สินค้า/มือ, ใบ 1 ชี้จุดสว่างสุด, ข้อความหลบสินค้า/มือ) + `callout-sets-preview.png` (3 แถว x 4 ใบ) ส่ง STP เลือก; STP เลือก -> `callout_sets.py --package <dir> --apply B` (เขียน post.json + annotated/) ห้ามเขียนทีละชุด/ทีละรอบ; ใส่ `"target": [tx,ty]` ต่อรูปได้ถ้าจุดอัตโนมัติผิด
- ตาตรวจ: ข้อความตรงกับภาพใบนั้น, คำเรียกสิ่งเดียวกันทั้ง 4 ใบ, ลูกศรไม่ทับสินค้า
- ตัวอย่างที่ STP เลือก (21 ธ.ค., มู่ลี่): แดดส่องโดน/พื้นกับโซฟา | มู่ลี่ลายไม้/ปรับใบได้ | ดึงสาย/ปรับองศาใบ | แดดหาย/ห้องยังสว่างอยู่ — ใบ 1 บอกสิ่งที่เห็น (ไม่ใส่เหตุผล), ใบ 2 ชื่อสินค้า+จุดเด่น, ใบ 3 action, ใบ 4 ผลที่เห็น
- ตัวอย่างอื่น (ตะกร้าผ้า): ผ้ารอซักกองอยู่/ข้างเตียง | ตะกร้าผ้า/แบบมีฝาปิด | เปิดฝา/ใส่ผ้าได้เลย | มุมข้างเตียง/ดูโล่งขึ้น
- STP ติ: "แสงในห้องนุ่มลงกว่าเดิม" (คลุมเครือ/อ้างผลที่วัดไม่ได้) ใช้คำที่เห็นในรูปจริงเท่านั้น
- callout 3 ชุดต้องทำตาม `rules/hook-callout-guide.md`: กฎข้อ 0 (รูป 1 ปัญหา > 2-3 ฟีเจอร์ที่แก้ปัญหานั้น > 4 ผลมุมเดิม); `callout-options.json` ต่อชุดมี `hook`, `rule0`, `score` (checklist 0-4 ครบ) + ระดับบนมี `recommended`; `callout_sets.py` เช็คให้: hook ชุดแนะนำ = brief.json hook = caption บรรทัดแรก, ห้ามราคาเป๊ะ (callout_lint ห้ามตัวเลข+บาท), `--apply` เขียน post.json `hook` ให้ Reel
