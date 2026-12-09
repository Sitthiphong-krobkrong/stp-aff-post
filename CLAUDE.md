# stp-aff-post — Claude Code Instructions

> **อ่าน `MEMORY.md` ทุกครั้งที่เริ่ม session** — เป็น shared memory ระหว่าง Claude และ Codex; อัปเดตเมื่อเรียนรู้สิ่งใหม่ที่ควร share ข้าม session หรือข้าม agent

## Mission
Agent ทำงานตั้งแต่เลือกสินค้า ตรวจข้อมูล และสร้างสื่อจนส่ง package ที่ผ่าน QA; STP ทำทั้งการตั้งเวลาและตรวจ scheduled posts ใน Facebook ก่อนเผยแพร่

## Flow

Agent เตรียม package ให้ครบสามรอบ; STP ตั้งเวลาและตรวจใน Facebook ห้ามอ้างว่าตั้งเวลาแล้วจนกว่าจะมีการยืนยันจาก Facebook หรือ STP
เริ่มจาก `python3 scripts/pipeline.py status` และ DB/`output/research/` ก่อนใช้ browser; CLI ใช้ตรวจคิวและข้อมูล snapshot ส่วน offer สด การสร้างลิงก์/Sub ID และการตรวจ redirect ให้ใช้ browser โปรไฟล์ Affiliate ที่ถูกต้องแบบ headless/background โดยไม่เปลี่ยนหน้าจอ STP

**กติกาหน้าจอสำหรับทั้ง Claude และ Codex:** ห้ามเปิดหน้าเว็บให้เห็นบนจอ ทำให้หน้าต่าง/แท็บเว็บเด้งขึ้นมา หรือสลับหน้าต่าง/แท็บ Chrome ของ STP เอง ใช้ CLI, API ที่ได้รับอนุญาต หรือ browser แบบ headless/background เท่านั้น หาก session Affiliate ที่ล็อกอินอยู่ใช้เบื้องหลังไม่ได้ ให้บันทึก blocked/QA pending และสิ่งที่ยังขาด; ห้ามเปิดเว็บแบบมีหน้าต่างเป็น fallback เว้นแต่ STP สั่งให้เปิดจอครั้งนั้นโดยชัดเจน ตรวจชื่อ profile, แท็บ และ URL ก่อนใช้ session Chrome โดยไม่รบกวนหน้าจอ STP

```
1. SCRAPE   — ใช้ Shopee Affiliate session แบบเบื้องหลัง ดึงสินค้า+รูป+link; affiliate link อ่านจาก **textarea** ใน modal (ไม่ใช่ input); image URL ให้ walk UP **3 ระดับ** จาก button แล้วหา img[src*="susercontent"] ตัวแรก; follow redirect ด้วย Python เพื่อ item_id
2. SELECT   — กรอง mass market ก่อน: ยอดขาย ≥ 1,000 orders, ราคา ฿100–400, everyday category (kitchen/home/phone accessories/cleaning) — ไม่ผ่านให้ข้ามทันที; จากนั้นตรวจ `output/published_index.json` (1 file) สำหรับ item_id + product_type ซ้ำ; เทียบค่าคอมต่อออเดอร์ ≥ ฿15 และภาพอ้างอิง; ประเมิน image_gen_risk ก่อน confirm
3. LINK     — สร้าง Affiliate link + Sub ID ทันทีหลัง product confirmed — ก่อน caption และ image gen เสมอ
4. CAPTION  — ดาวน์โหลด + เปิดดู ref image จริงก่อนเสมอ จึงค่อยเขียน caption
5. IMAGE    — **Claude เขียน `image-generation.md` input spec (Product shape, Grounding, Scene, 4 shots พร้อม camera distance keyword) ก่อนเสมอ** → Codex รับ brief แล้วรัน `image_gen`; ถ้าไม่มี brief ให้หยุดและแจ้ง STP; Claude ใช้ ChatGPT web ได้เฉพาะเมื่อทำเบื้องหลังโดยไม่เปิดหรือสลับจอ
6. STRUCTURAL QA — `python scripts/pipeline.py qa --source <dir> --check-only` (0 AI tokens) → ถ้าผ่านค่อยทำ AI visual QA โดย **อ่าน `combined-preview.png` ก่อน 1 call**; เปิดรูปรายตัวเฉพาะเมื่อพบ issue ใน combined-preview เท่านั้น (ประหยัด ~75% image token)
7. PACKAGE  — รวมรูปใหม่ + caption + affiliate link และตรวจ item/sub ID ซ้ำ
8. HM SCHEDULE — STP ตั้งเวลาโพสต์ที่ 07:00, 12:00, 21:00 ผ่าน Facebook แล้วแจ้ง Agent; Agent ย้าย package จาก `ready-to-post/` → `scheduled/` ทันที
9. HM REVIEW — STP ตรวจโพสต์และเวลาใน Facebook และแก้/ยกเลิกก่อนเวลาเผยแพร่หากพบปัญหา; หลัง post เผยแพร่จริง Agent ย้าย package จาก `scheduled/` → `published/`
```

## Daily posting cadence
- เตรียม 3 สินค้าไม่ซ้ำกันต่อวัน เป็น 3 packages สำหรับรอบ 07:00, 12:00 และ 21:00 เวลาไทย (`Asia/Bangkok`)
- กำหนดหนึ่งสินค้าต่อหนึ่งรอบ และเขียนรอบเป้าหมายไว้ใน package/ข้อมูลโพสต์
- ตรวจ listing, affiliate link และ commission จากแหล่งข้อมูลจริงก่อนเลือก และตรวจสถานะก่อนนำสินค้าที่เคยอยู่ในคิวกลับมาใช้
- Agent ส่ง package ที่ผ่าน gates ให้ STP ตั้งเวลาและตรวจ scheduled posts ใน Facebook

## Hard boundaries
- STP ตั้งเวลาโพสต์ล่วงหน้าผ่าน Facebook หลัง package ผ่าน QA; ห้ามเผยแพร่ทันทีโดยข้ามรอบตั้งเวลา
- ต้องเหลือเวลาพอให้ STP ตรวจ แก้ หรือยกเลิก scheduled post ก่อนถึงเวลาเผยแพร่
- ห้าม invent ราคา, ค่าคอม, รีวิว, คุณสมบัติที่ไม่มีในข้อมูลต้นทาง
- ห้ามใช้รูปจาก listing โดยตรง — ต้อง gen รูปใหม่เสมอ
- ห้ามใส่ secret / password ในโค้ดหรือ commit
- ใน Claude Code ให้ใช้ ChatGPT web ผ่าน Chrome MCP เฉพาะเมื่อทำเบื้องหลังโดยไม่เปิดหรือสลับจอ; อย่าเรียก OpenAI API
- Codex ใช้ `image_gen` ได้โดยตรง ภาพที่ได้จะไม่ปรากฏในประวัติ ChatGPT web

## Caption rules
- **ดาวน์โหลด + เปิดดู ref image จริงก่อนเสมอ** — ห้ามเขียน caption โดยอิงจากชื่อสินค้าหรือ search result เพียงอย่างเดียว
- **ใช้ Read tool อ่าน `.claude/skills/stp-affiliate-caption/SKILL.md` ทุกครั้งที่เขียน caption** — อ่านก่อนเขียนเสมอ; skill กำหนด template, angle selection, scoring rubric และ quality gate ครบถ้วน (Skill tool ไม่รองรับ custom project skills)
- Angle ไม่บังคับ Pain–Solution ทุกสินค้า — เลือกตามประเภท: Problem–Solution / Lifestyle / Feature–Benefit / Convenience ตาม skill
- CTA บรรทัดสุดท้าย: `พิกัดสินค้า: <URL>` (ตาม skill) — ห้ามใช้รูปแบบอื่น
- Hashtag 3–6 รายการ รวม `#STPPicks` และ `#ShopeeAffiliate`; วางก่อนบรรทัดพิกัด
- Quality gate: score ≥ 8.0 ถึงจะ READY; ต่ำกว่า 8.0 ต้องแก้ก่อน save
- **ห้ามมี style label ในไฟล์ที่บันทึก** — ห้ามเขียน `[Style A:]` หรือ label draft ใดๆ ลงใน `caption.txt` หรือ `post.json`; save final clean text เท่านั้น

## Product selection rules
- **Image gen risk screen (ทำก่อน confirm product):** ประเมินว่า product type นั้น image_gen สามารถ reproduce ได้แม่นยำหรือไม่ Categories ที่มีความเสี่ยงสูง (`image_gen_risk_high`): ปลั๊กไฟ/เต้ารับ, สายชาร์จที่ต้องแสดง port configuration เฉพาะ, อุปกรณ์ไฟฟ้าที่มี port/connector หลายแบบ — flag ให้ STP ทราบก่อน หรือเลือก product อื่นแทน; ถ้าเริ่ม package ไปแล้วและ image_gen ทำสินค้าออกมาไม่ถูก ให้ archive ทันทีและหา replacement แทนการรีเจนซ้ำ
- **Product selection priority: mass market + proven demand first** — เลือกสินค้าที่มียอดขาย ≥ 1,000 orders, ราคา ฿100–400, ใช้ในชีวิตประจำวัน ทุกบ้านเข้าใจได้ทันที (kitchen, home, phone accessories, cleaning) — เลี่ยงสินค้า niche เช่น อุปกรณ์รถ เครื่องมือช่าง สินค้า professional; skip food unless STP explicitly asks for food.
- Before creating a `research/02-candidates/` folder, download at least one actual image from the same item-ID listing into `original/`, visually check the product type, and record the file path and source URL in `product.json` and the research note. An image URL or search result alone is insufficient. Keep leads without a verifiable exact-listing image in `research/01-scrapes/` or archive them with a reason; never substitute a similar product image.
- Before selection, check `output/published_index.json` (single read) for item_id and product_type conflicts — this replaces scanning `output/published/` folders one by one. Treat an already posted same or near-identical product_type as used; archive the candidate with the reason instead of counting it as a missing post. Update `published_index.json` every time a package moves to `output/published/`.
- **run `check-candidate` ก่อนสร้าง candidate folder ทุกครั้ง (บังคับ):** `python3 scripts/pipeline.py check-candidate --item-id <id> --product-type <type>` — ตรวจ item_id และ product_type พร้อมกันใน published_index และ pipeline; ถ้าผลแสดง CONFLICT ให้ archive candidate ทันทีพร้อมเหตุผล และหาสินค้าอื่นแทน ห้ามสร้างไฟล์ใน `research/02-candidates/`
- Confirm that the Affiliate offer and listing have the same item ID, and verify the product facts used in the caption, sales, and social-channel commission before selecting a product for a package. Keep incomplete evidence in `research/02-candidates/` with the missing checks recorded.
- Use `scripts/select.py` scores only to rank candidates that passed category and duplicate checks. A high score does not replace verified offer, Affiliate link with Sub ID, actual listing reference image, or product-image fidelity.
- Compare the offer price, sales count, social-channel commission rate, and estimated commission per order (`price × rate`) together. Do not select by the highest rate or sales count alone. For variant-dependent prices, show a range only when the price and rate for each included variant are verified; otherwise mark the estimate unknown. An estimate is not actual earnings.
- **Minimum commission gate: estimated commission per order (`price × social-channel rate`) must be ≥ ฿15.** Archive candidates that do not meet this threshold with reason `commission_below_threshold`. STP may override manually for exceptional cases.
- On Shopee Affiliate, `% ลด` is the product discount, not commission. Use the percentage labeled `อัตราค่าคอมมิชชัน` for the same offer and store discount and commission in separate fields.
- Move a package to `ready-to-post` only after its exact-item Affiliate link/Sub ID, archived listing image, and generated-image fidelity have been checked.
- **Agent ต้องตรวจ affiliate link destination ก่อน ready-to-post ทุกครั้ง** — เปิด short link ในเบราว์เซอร์ตรวจว่า redirect ไปถึงหน้าสินค้า Shopee ที่มี item ID ตรงกัน แล้วบันทึกผลใน `product.json` (`affiliate_link_destination_check`); ห้ามปล่อยให้ STP ตรวจเอง

## Package schema (ต้องมีตั้งแต่สร้าง post.json)

| Field | ค่า | หมายเหตุ |
|-------|-----|----------|
| `package_type` | `"production_qa_pending"` | สำหรับ package สินค้าจริงระหว่าง QA |
| `publish_allowed` | `false` | บังคับ; STP ควบคุมการเผยแพร่ผ่าน Facebook |
| `caption` | ข้อความเดียวกับ `caption.txt` | เขียนพร้อมกันจากแหล่งเดียว |
| `product_name` | ต้องตรงกับ `product.json` | copy ตรงๆ ไม่ตัดหรือเพิ่ม |
| `image_paths` | `["annotated/01-hero.png", "annotated/02-close-up.png", "annotated/03-wide-angle.png", "annotated/04-context.png"]` | canonical names เสมอ |
| `image_callouts` | keys: `01-hero.png`, `02-close-up.png`, `03-wide-angle.png`, `04-context.png` | ตรงกับ image_paths |
| `listing_reference_img_path` | `"original/ref-512.webp"` | **required ตั้งแต่สร้าง product.json**; ต้องเป็น .webp เสมอ |
| `listing_reference_img_url` | URL ต้นทางจาก susercontent | **required**; บันทึกพร้อมกับการดาวน์โหลดไฟล์ |

## Image generation rules
- **สไตล์ภาพ: Authentic Commercial UGC** — ภาพมือถือที่เป็นธรรมชาติ สินค้าเด่น ฉากบ้านสะอาดสมเหตุสมผล แสงและบรรยากาศตามโจทย์ของ STP; ไม่จงใจทำภาพสั่น เบลอ รก หรือสกปรก และไม่ใช้ฉาก studio/โฆษณาที่จัดเกินจริง
- **สมดุลฉาก UGC:** ฉากบ้านจริงควรเรียบ สะอาด และมีของประกอบเท่าที่ช่วยให้รู้สึกว่าใช้งานจริง; ให้มีความไม่เป๊ะจากมุมมือถือหรือแสงธรรมชาติเล็กน้อย แต่ไม่รก สกปรก หรือชำรุดหนัก และไม่เนี้ยบสมมาตรจนเหมือนโชว์รูมหรือภาพโฆษณา
- **สินค้าเป็นจุดสนใจหลักทุกภาพ:** ให้เห็นสินค้าหรือรายละเอียดที่ภาพนั้นตั้งใจสื่อชัดเจนและครบ ไม่ให้ฉากหรือของประกอบแย่งความเด่น; ภาพมุมกว้างยังต้องเห็นสินค้าเด่น ไม่ใช่ภาพห้องที่มีสินค้าเล็กอยู่ในมุม หลีกเลี่ยงการบังคับเปอร์เซ็นต์ขนาดตายตัวจนสัดส่วนสินค้าผิดจริง
- **ฉากเดียวกันทั้งอัลบั้ม:** ระบุจุดสังเกตของห้อง แสง โทนสี และของประกอบหลักชุดเดียวกันใน prompt ทั้ง 4 ภาพ; เปลี่ยนมุมกล้อง ระยะ หรือรายละเอียดสินค้า ไม่เปลี่ยนห้องหรือสร้างของประกอบใหม่ที่ทำให้ดูเป็นคนละสถานที่
- ส่งรูป original ให้เครื่องมือสร้างภาพของ agent ดูเป็น reference
- ใช้ reference เพื่อรักษารูปร่าง สี วัสดุ และรายละเอียดของสินค้าเท่านั้น; ห้ามคัดลอกฉาก พื้นหลัง มุมกล้อง หรือองค์ประกอบจากรูป reference แม้เป็นรูปจริงจากผู้ใช้ ให้สร้างฉากใหม่ตามโจทย์และใช้ฉากนั้นต่อเนื่องทั้งอัลบั้ม
- **ใช้ Codex `image_gen` สำหรับภาพหลัก 4 UGC**; Claude Code ใช้ ChatGPT web ผ่าน Chrome MCP ได้เฉพาะเมื่อทำเบื้องหลังโดยไม่เปิดหรือสลับจอ แต่ Codex image_gen ให้ผลดีกว่า
- **resize listing reference เป็น max 512×512 ก่อนส่งเข้า `image_gen` ทุกครั้ง** — ใช้ `sips --resampleHeightWidth 512 512 input.webp --out ref-512.webp` (macOS) หรือ Python PIL; ลด input token ~73% โดยไม่กระทบ shape/color/material; บันทึก path ของไฟล์ที่ resize แล้วใน `image-generation.md`
- **ลำดับ image_gen: สร้าง 01-hero ก่อน 1 call จากนั้นส่ง 02, 03, 04 พร้อมกัน (parallel) ใน 1 ชุด** — ทั้งสี่ call ใช้ ref-512 เป็น reference; ไม่ส่ง hero เป็น reference สำหรับ 02-04
- Codex: เรียก `image_gen` โดยแนบรูปอ้างอิงที่ resize แล้ว แล้ว copy ภาพจาก generated output เข้า `output/`
- **UGC prompt template (บังคับทุก call):** ทุก prompt ต้องมีครบ 3 ส่วน:
  1. **Scene authenticity** — ฉากบ้านจริงที่สะอาด น่าเชื่อ มีของประกอบเท่าที่ช่วยบอกการใช้งาน; เพิ่มของประกอบ casual 1–2 ชิ้นที่บอกว่ามีคนอยู่จริง เช่น แก้วน้ำ รีโมต หนังสือ จาน ตะเกียบ (`a few casual everyday objects suggesting the space is lived-in`)
  2. **Camera and physical plausibility** — `natural smartphone photo, clear product, believable scale and perspective, realistic contact and light, product resting firmly on surface with soft shadow underneath, one-directional natural light from window or single ambient source creating realistic uneven shadows`; ไม่จงใจทำภาพสั่น เบลอ หรือครอปผิดพลาด
  3. **Negative block** — `NOT studio lighting, NOT advertising style, NOT artificial clutter, NOT dirt, NOT deliberate blur or camera shake, NOT invented product details, NOT fake logos or promotional text, NOT floating, NOT hovering above surface, NOT unrealistic scale, NOT showroom, NOT interior design magazine photo, NOT CGI, NOT 3D render, NOT perfectly even lighting, NOT symmetrical composition`; รักษาโลโก้และรายละเอียดจริงจาก reference; ห้ามบังคับ % ขนาดสินค้าตายตัว ใช้ `clearly visible, medium shot` แทน
- **ฉากสินค้าทำความสะอาด:** ภาพรวมต้องสะอาดและน่าใช้ โดยเฉพาะภาพอุปกรณ์ขัดห้องน้ำ; ใช้ห้องน้ำที่ได้รับการดูแล กระเบื้องและยาแนวสะอาด พื้นแห้ง อ่างไม่มีคราบ ฉากรกได้เล็กน้อยแบบบ้านใช้งานจริง แต่ห้ามมีคราบรา คราบหนัก ขยะ หรือความเลอะที่ดูไม่ถูกสุขอนามัย; ให้ตัวสินค้าเด่นและไม่สื่อประสิทธิภาพเกินหลักฐาน
- **Claude เขียน `image-generation.md` input spec ก่อนส่งให้ Codex gen (บังคับ)** — ไฟล์นี้มีทั้ง (1) input spec ที่ Claude เขียน: Product shape, Grounding, Scene, 4 shot descriptions รวมถึง camera distance keyword สำหรับ 02/03; และ (2) provenance log ที่ Codex บันทึกหลัง gen; **ถ้าไม่มี shot brief ให้หยุดและแจ้ง STP — ห้ามส่ง Codex gen โดยไม่มี brief จาก Claude และห้ามใช้ default แทน**
- **Shot brief standard ที่ Claude ต้องเขียน:** brief ของ `02-close-up` ต้องมีคำว่า `camera SUBSTANTIALLY closer than 01-hero`; brief ของ `03-wide-angle` ต้องมีคำว่า `camera NOTICEABLY farther back than 01-hero`; shots ที่เสี่ยงสับสน (static vs. action, face-down vs. screen-side, upright vs. collapsed) ต้องมี explicit negatives
- **เมื่อต้อง REGEN:** ก่อน overwrite ให้ย้ายไฟล์เดิมเข้า `generated/archive/` พร้อมเพิ่ม suffix `_v1`, `_v2` เช่น `generated/archive/01-hero_v1.png` เพื่อเก็บไว้เทียบ; `generated/` ต้องมีแค่ 4 ไฟล์ canonical เสมอ เพราะ QA ตรวจจำนวนไฟล์
- **01-hero ต้องสื่อ value ได้ก่อนอ่าน caption — ห้าม showroom:** สินค้าที่มีพื้นที่เก็บของที่เห็นชัด (ชั้นวาง, ตู้, กระเป๋า, กล่อง ฯลฯ) ห้ามโชว์ชั้น/ช่อง/พื้นที่ภายในว่างเปล่าทั้งหมด — ให้มีของวางหลวมๆ 2–4 ชิ้นตาม use case จริง (`a few [relevant items] loosely and naturally placed, not neatly arranged, not implying a bundle`); ตัวอย่าง: tool-cart → `wrench, screwdriver, spray can loosely on shelves`; tote-bag → `notebook and water bottle partially inside`; tool-cabinet → `a few tools partially visible in open drawer`; shot 02/03/04 ใช้ judgment ตาม brief ปกติ
- **บทบาทแต่ละ shot — แต่ละ shot ตอบคำถามคนละข้อของผู้ซื้อ (บังคับทุก product ทุก brief):**
  - `01-hero`: ตอบ **"น่าซื้อไหม — ได้อะไร"** — medium shot เห็นสินค้าเต็มตัว; สินค้าที่มีพื้นที่เก็บของต้องแสดง after state (มีของวางหลวมๆ ตาม use case); สินค้าทั่วไปแสดงในสภาพพร้อมใช้งาน ไม่ใช่ empty showroom
  - `02-close-up`: ตอบ **"ทำมาดีไหม — วัสดุคุณภาพแค่ไหน"** — กล้อง **ใกล้กว่า hero อย่างชัดเจน** โฟกัสรายละเอียดชิ้นเดียว เช่น วัสดุ พื้นผิว โลโก้ กลไก — แสดง **ตัวสินค้าจริงที่ผู้ซื้อได้รับ** ไม่ต้องใส่ของประกอบ ห้ามใช้มุมเดิมกับ hero
  - `03-wide-angle`: ตอบ **"ใหญ่แค่ไหน — เข้ากับ space ฉันได้ไหม"** — กล้อง **ห่างกว่า hero** เห็นฉากรอบข้าง (เฟอร์นิเจอร์ หน้าต่าง พื้น) เพื่อให้ประเมิน scale ได้ — ไม่จำเป็นต้องมีของประกอบเพิ่ม สินค้ายังเด่นชัด
  - `04-context`: ตอบ **"ฉันจะใช้มันยังไงในชีวิตจริง"** — ต้องมี **human element** แสดงให้เห็นว่าสินค้ากำลังแก้ปัญหาหรือส่ง value ให้คนจริงๆ; **default คือ hand/arm only** (`a hand and forearm naturally [action]`) — ห้ามโชว์ใบหน้าหรือคนเต็มตัว ยกเว้นสินค้าที่ต้องสวมใส่หรือพกพาบนร่างกาย (เช่น กระเป๋าสะพาย) ที่อนุญาตให้เห็นถึงไหล่/ลำตัวได้; ต้องต่างจาก hero มากที่สุดในชุด; **ต้องตรงตาม brief ทุกรายละเอียด**; ห้าม gen ภาพ hero ซ้ำในชื่อ context
- **สายไฟสินค้าไฟฟ้า (บังคับทุก shot สำหรับสินค้าที่ใช้สายปลั๊ก):** แสดงสายไฟในทุกภาพของอัลบั้ม — `power cord visible exiting from [base/back] of the [product], running naturally along the [floor/counter] and off-frame toward an outlet`; ห้ามซ่อนสายไฟ เพราะทำให้สินค้าดูลอยจากความจริง; ระบุตำแหน่งที่สายออก (ฐาน/ด้านหลัง) ตาม per-product brief ใน `image-generation.md`
- บันทึก provider, prompt, source image, เวลาสร้าง และชื่อไฟล์ใน `image-generation.md`
- ใช้อัลบั้ม 4 รูป UGC ต่อ 1 โพสต์เสมอ โดยรูปแรกเป็น Hero เห็นสินค้าชัด และรูปที่ 2–4 เล่นบทบาทต่างกัน (close-up / wide-angle / context) ตาม brief
- สร้างภาพหลักเป็นไฟล์เดี่ยวแยกกัน 4 ไฟล์ ห้ามใช้ collage แทนภาพอัลบั้ม
- หลังได้ภาพหลัก ให้สร้างภาพรวม QA 1 ไฟล์:
  - `combined-preview.png` — ตาราง 2×2 ไม่ใส่ข้อความ ใช้ `scripts/combined_preview.py` (local script ไม่เสีย token)
- ภาพรวมนี้ใช้สำหรับ QA เท่านั้น ไม่โพสต์ Facebook และไม่ใส่ในลำดับภาพ `post.json`; **ห้ามสร้าง `combined-preview-with-callouts.png` โดยเด็ดขาด** — เปลือง token image_gen โดยไม่จำเป็น และเลิกใช้แล้ว
- หลัง QA ภาพผ่าน ให้วาง text callout บนรูปทั้ง 4 ด้วย `scripts/overlay.py --package <dir>`:
  - เขียน `image_callouts` ลง `post.json` ก่อนรัน overlay — format: `{"01-hero.png": [{"text": "คำ1 คำ2 คำ3", "x": 0.5, "y": 0.3}], ...}`; callout 1 ตัวต่อรูป สั้น **2-6 กลุ่มคำ คั่นด้วย space** ภาษาไทย casual และตรงกับสิ่งที่เห็นจริง — เขียนให้ธรรมชาติ ห้ามตัด compound word ด้วย space เพื่อให้ครบ min; ใช้เพียง `x`, `y` สำหรับตำแหน่งข้อความ ค่าอยู่ใน [0, 1]
  - overlay.py อ่าน `image_callouts` จาก `post.json` อัตโนมัติ → ผลลัพธ์ใน `annotated/`
  - font: Sriracha-Regular (assets/fonts/); style: pill — พื้นขาวกึ่งโปร่งใส มุมมน text สีเข้ม; ไม่มีเส้นหรือลูกศร
  - หลัง overlay เสร็จ ให้อัปเดต `image_paths` ใน `post.json` ให้ชี้ไปที่ `annotated/` — รูปเหล่านี้คือสิ่งที่ STP upload ขึ้น Facebook
- ห้ามใช้รูป original โดยตรง (ลิขสิทธิ์ร้านค้า)
- ตรวจว่ารูปที่ gen สินค้าตรงกับของจริง ไม่บิดเบือน

## File structure
- `output/research/` — JSON ข้อมูลสินค้าที่ค้นพบ เก็บไว้คัดเลือกภายหลัง
- `output/research/02-candidates/YYYY-MM-dd/<item-id>-<product>/` — candidate จัดตามวันโพสต์เป้าหมาย (Asia/Bangkok); ตรวจ item ID ซ้ำข้ามวันที่กับ ready/published
- `output/research/00-archive/` — candidate ที่เลือกไปทำ package แล้ว, ซ้ำ, ใช้ต่อไม่ได้ หรือ package ที่ยังไม่มีรอบโพสต์ พร้อมเหตุผล
- `output/research/spare/` — package ที่ gen รูปครบแล้วแต่ไม่ผ่าน mass market criteria (niche/ราคาเกิน); เก็บไว้ใช้ถ้ามีโอกาสหรือ STP ต้องการทดลอง niche
- `output/research/03-qa-pending/YYYY-MM-dd_HHmm-<product>/` — package ที่มีรอบแล้วแต่ยังรอ QA ภาพหรือ variant; ยังไม่ส่งให้ STP ตั้งเวลา
- `output/ready-to-post/pending-slot/<item-id>-<product>/` — package สำเร็จที่ยังรอรอบโพสต์
- `output/ready-to-post/YYYY-MM-dd_HHmm-<product>/` — package ที่ผ่าน QA และมีรอบโพสต์ที่กำหนดแล้ว รอ STP ตั้งเวลาใน Facebook
- `output/scheduled/YYYY-MM-dd_HHmm-<product>/` — STP ตั้งเวลาใน Facebook แล้ว รอโพสต์จริง; Agent ย้ายจาก ready-to-post → scheduled เมื่อ STP แจ้งว่าตั้งแล้ว
- `output/published/<date>-<product>/` — package ที่โพสต์แล้ว เก็บพร้อม log/สถิติ
  - `product.json` — ข้อมูลสินค้าที่ดึงมา
  - `original/` — รูปจาก listing (reference เท่านั้น ห้ามโพสต์)
  - `generated/` — รูปที่ ChatGPT web หรือ Codex `image_gen` สร้างใหม่ (clean ไม่มี text)
  - `annotated/` — รูปที่ผ่าน overlay.py แล้ว (มี text callout); ใช้โพสต์ Facebook จริง
  - `image-generation.md` — provenance และ prompt ของภาพ
  - `caption.txt` — caption สำหรับ FB post
  - `post.json` — package สำเร็จ (caption + image_paths → annotated/ + image_callouts + link)

## Video production rules
- **Manual workflow เท่านั้น** — ไม่ต้อง automate; ดูรายละเอียดใน `videos/README.md`
- **Input**: 4 ภาพจาก `annotated/` ตามลำดับ (01-hero, 02-close-up, 03-wide-angle, 04-context) อัปโหลดเข้า Google Flow ด้วยตนเอง
- **Prompt**: ใช้ Universal Master Prompt จาก `videos/UNIVERSAL_VIDEO_PROMPT.md` ทั้งชุดโดยไม่แก้ไข — ห้ามเขียน prompt แยกต่อสินค้าโดยไม่ได้รับอนุญาต
- **Settings**: Aspect Ratio 9:16, single generation, output 1
- **Publishing schedule**: 21:00 Photo Post, 22:00 Facebook Reels; ยังทดลองอยู่
- **Platforms**: Facebook Reels, TikTok, Shopee Video
- **Credits**: ~12–24 credits/generation; ตรวจก่อน generate; ห้าม generate ซ้ำโดยไม่จำเป็น
- ห้าม implement video automation เว้นแต่ STP สั่งชัดเจน; ห้าม modify Universal Master Prompt โดยไม่ได้รับอนุมัติ
- **Video product selection — 1 ตัวต่อวัน:** เมื่อเลือกสินค้า 3 ตัวต่อวันแล้ว ให้ประเมิน Video Suitability Score (VSS) จาก `videos/PRODUCT_SELECTION.md` และเลือก 1 ตัวที่มี Tier สูงสุดเป็น video candidate; บันทึก `video_suitability_tier` และ `video_recommended: true` ใน `product.json`; ถ้า Tier ต่ำกว่า B (< 60) ทั้งวัน ให้แจ้ง STP ก่อนตัดสินใจ; **วาง `video-candidate.md` ไว้ใน folder ของสินค้าที่เลือก** เพื่อให้ STP เปิด folder มาเห็นได้ทันที
