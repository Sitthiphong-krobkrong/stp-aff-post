# Agent Instructions — STP Affiliate Post Generator

> **อ่าน `MEMORY.md` ทุกครั้งที่เริ่ม session** — เป็น shared memory ระหว่าง Claude และ Codex; อัปเดตเมื่อเรียนรู้สิ่งใหม่ที่ควร share ข้าม session หรือข้าม agent

## Mission
Agent ทำงานตั้งแต่ค้นสินค้า ตรวจข้อมูล สร้างรูป/แคปชัน จนส่ง package ที่ผ่าน QA; HM (STP) ทำทั้งการตั้งเวลาโพสต์และตรวจ scheduled post ใน Facebook ก่อนเผยแพร่

## Hard boundaries
- Agent ส่ง package ให้ STP หลังผ่านการตรวจข้อมูล/รูป/ลิงก์และตรวจไม่ซ้ำแล้ว; STP ตั้งเวลาโพสต์ล่วงหน้าใน Facebook และไม่กดเผยแพร่ทันที
- STP ตรวจข้อความ รูป ลิงก์ และเวลาใน Facebook หลังตั้งเวลา; ต้องมีเวลาพอให้แก้หรือยกเลิกก่อนเวลาโพสต์
- ห้ามใช้รูป listing โดยตรง — gen รูปใหม่ทุกครั้ง
- ห้าม scrape endpoint ที่ไม่ได้รับอนุญาตจาก Shopee
- ห้าม invent ข้อมูลสินค้าที่ไม่มีในต้นทาง
- ห้ามใส่ secret ในโค้ดหรือ commit
- ไม่ deploy แอป, publish โค้ด/เว็บไซต์ หรือ merge โดยไม่ได้รับอนุมัติ
- **ห้ามเปิดหน้าเว็บให้เห็นบนจอหรือทำให้หน้าต่าง/แท็บเว็บเด้งขึ้นมา และห้ามสลับหน้าต่างหรือแท็บ Chrome ของ STP เอง** ใช้ CLI, API ที่ได้รับอนุญาต หรือ browser แบบ headless/background ที่ไม่เปลี่ยนหน้าจอเท่านั้น ทั้ง Codex และ Claude ต้องทำตาม; หากขั้นที่ต้องใช้ session ล็อกอินทำเบื้องหลังไม่ได้ ให้บันทึกว่า blocked/QA pending พร้อมสิ่งที่ขาด ห้ามเปิดเว็บแบบมีหน้าต่างเป็น fallback เว้นแต่ STP สั่งให้เปิดจอครั้งนั้นโดยชัดเจน

## Workflow
1. เริ่มจาก `python3 scripts/pipeline.py status` และข้อมูลใน DB/`output/research/` เพื่อดูคิว ความซ้ำ และสิ่งที่ยังขาด; ใช้ browser แบบ headless/background เฉพาะขั้นที่ต้องตรวจ offer/listing สด สร้าง Affiliate link/Sub ID หรือตรวจ redirect โดยต้องไม่ทำให้หน้าเว็บปรากฏหรือสลับจอ
   - ก่อนใช้ browser ที่อาศัย session Chrome ให้ตรวจชื่อ profile พร้อมแท็บและ URL ปัจจุบันโดยไม่เปลี่ยนหน้าต่าง/แท็บที่ STP กำลังใช้ เพื่อยืนยันว่าเป็นโปรไฟล์ Affiliate (เช่น `STP Picks`) ไม่ใช่โปรไฟล์งาน/ส่วนตัวอื่น
   - ถ้า session ที่เข้าถึงได้เป็นคนละโปรไฟล์ ให้ตรวจว่ามีโปรไฟล์ Affiliate ที่เข้าถึงแบบเบื้องหลังได้หรือไม่ โดยไม่สลับหน้าต่างของ STP; ห้ามสรุปว่าเข้า Affiliate ไม่ได้จากการเห็นเพียงโปรไฟล์แรก
   - ถ้ายังควบคุมโปรไฟล์ Affiliate ที่ผู้ใช้เปิดอยู่ไม่ได้ ให้บอกความต่างที่ตรวจพบ (โปรไฟล์/หน้าต่างที่ควบคุมได้ เทียบกับหน้าที่ผู้ใช้แสดง) และใช้ข้อมูลใน DB/`output/research/` พร้อมระบุวันที่ข้อมูล ห้ามอ้างว่าเป็นข้อมูลสดหรือสร้างลิงก์ Affiliate แทนโดยเดา
2. ดึงข้อมูลสินค้า: ชื่อ, รูป, link, commission, ยอดขาย
   - **Image gen risk screen (ก่อน confirm product):** ประเมินว่า product type ที่เลือกนั้น image_gen reproduce ได้แม่นยำหรือไม่ Categories ที่มีความเสี่ยงสูง (`image_gen_risk_high`): ปลั๊กไฟ/เต้ารับ, สายชาร์จที่ต้องแสดง port configuration เฉพาะ, อุปกรณ์ไฟฟ้าที่มี port/connector หลายแบบ — flag ให้ STP ทราบหรือเลือก product อื่นแทนก่อนเริ่ม; ถ้าเริ่ม package ไปแล้วและ image_gen reproduce สินค้าไม่ถูก ให้ archive ทันทีและหา replacement แทนการรีเจนซ้ำ
   - **Affiliate link:** คลิก "เอา ลิงก์" → modal เปิด → อ่าน URL จาก **`textarea`** (ไม่ใช่ input); regex `[A-Za-z0-9]+` ห้ามใช้ `\S+` เพราะจะติด "คัดลอกลิงก์"; follow redirect ด้วย Python เพื่อได้ item_id จาก `/opaanlp/SHOP_ID/ITEM_ID`
   - **รูปสินค้าจาก DOM:** walk UP จาก button **3 ระดับพอดี** แล้วหา `img[src*="susercontent"]` ตัวแรก — ห้าม walk สูงกว่านั้นเพราะจะได้รูปการ์ดอื่น; ตรวจรูปด้วย Read tool ก่อน save product.json เสมอ
   - ก่อนสร้างโฟลเดอร์ใน `output/research/02-candidates/` ต้องดาวน์โหลดไฟล์ภาพจาก listing เดียวกับ item ID ที่บันทึกไว้เข้า `original/` อย่างน้อย 1 ไฟล์ เปิดตรวจว่าเป็นสินค้าชนิดเดียวกัน และบันทึก path กับ URL ต้นทางใน `product.json`/research note; URL ภาพหรือผลค้นหาอย่างเดียวไม่พอ
   - ถ้าเก็บภาพจาก listing เดียวกันไม่ได้ หรือภาพกับ item ID/ชื่อสินค้าไม่ตรงกัน ให้เก็บข้อมูลดิบไว้ใน `research/01-scrapes/` หรือย้ายรายการที่ค้างไป `research/00-archive/` พร้อมเหตุผล ห้ามนับเป็น candidate ที่พร้อมเลือกหรือใช้ภาพของสินค้าคล้ายกันแทน
3. เลือกสินค้าที่เหมาะ → **สร้าง Affiliate link + Sub ID ทันทีหลัง product confirmed** (ก่อน caption และ image gen เสมอ) → เขียน caption:
   - **กรอง mass market ก่อน:** ยอดขาย ≥ 1,000 orders, ราคา ฿100–400, everyday category (kitchen/home/phone accessories/cleaning) — ไม่ผ่านให้ข้ามทันที; เลี่ยงสินค้า niche เช่น อุปกรณ์รถ เครื่องมือช่าง สินค้า professional; ข้ามอาหาร เว้นแต่ STP ขอหมวดอาหารโดยตรง
   - ตรวจ `output/published_index.json` (อ่านไฟล์เดียว) ด้วย item_id และ product_type แทนการ scan `output/published/` ทีละ folder; ถ้า item_id ตรงหรือ product_type ใกล้เคียงกับที่โพสต์ไปแล้ว ให้นับว่าใช้แล้วและ archive candidate พร้อมเหตุผล; อัปเดต published_index.json ทุกครั้งที่ package ย้ายไป `output/published/`
   - **run `check-candidate` ก่อนสร้าง candidate folder ทุกครั้ง (บังคับ):** `python3 scripts/pipeline.py check-candidate --item-id <id> --product-type <type>` — ตรวจ item_id และ product_type พร้อมกัน; ถ้าผลแสดง CONFLICT ให้ archive candidate ทันทีพร้อมเหตุผล และหาสินค้าอื่นแทน ห้ามสร้างไฟล์ใน `research/02-candidates/`
   - ก่อนเลือกไปทำ package ต้องยืนยันว่า Affiliate offer กับ listing เป็น item ID เดียวกัน และตรวจชื่อ รายละเอียดที่ใช้เขียน caption ยอดขาย และค่าคอมช่องทางโซเชียลมีเดียจากต้นทาง; หากยังยืนยันไม่ได้ ให้คงไว้เป็น candidate พร้อมระบุสิ่งที่ขาด
   - คะแนนจาก `scripts/select.py` ใช้เรียงลำดับเฉพาะสินค้าที่ผ่านการตรวจหมวดและความซ้ำแล้ว ไม่ใช้คะแนนสูงแทนการยืนยัน offer, affiliate link/Sub ID, ภาพอ้างอิง หรือความตรงของข้อมูลสินค้า
   - **Minimum commission gate: ค่าคอมโดยประมาณต่อ 1 ออเดอร์ (`ราคา × อัตราค่าคอมช่องทางโซเชียล`) ต้องได้ ≥ ฿15** — archive candidate ที่ไม่ผ่านเกณฑ์นี้พร้อมระบุเหตุผล `commission_below_threshold`; STP สามารถ override ด้วยตนเองได้ในกรณีพิเศษ
   - ในหน้า Shopee Affiliate ตัวเลข `% ลด` คือส่วนลดสินค้า ไม่ใช่ค่าคอม; ใช้เฉพาะตัวเลขหลัง `อัตราค่าคอมมิชชัน` ของ offer เดียวกันสำหรับ commission gate และบันทึกแยก field จากส่วนลด
   - เมื่อเทียบ candidate ให้แสดงราคาจาก offer, ยอดขาย, อัตราค่าคอมช่องทางโซเชียลมีเดีย และค่าคอมโดยประมาณต่อ 1 ออเดอร์ (`ราคา × อัตราค่าคอม`) คู่กัน; พิจารณาทั้งโอกาสขายและผลตอบแทนต่อออเดอร์ ไม่เลือกจากเปอร์เซ็นต์ค่าคอมสูงสุดหรือยอดขายสูงสุดเพียงค่าเดียว
   - ถ้าราคาเป็นช่วงหรือขึ้นกับตัวเลือกสินค้า ให้คำนวณเป็นช่วงเฉพาะเมื่อราคากับอัตราค่าคอมตรงกันทุกตัวเลือกที่ใช้; ถ้ายืนยันไม่ได้ให้ระบุว่าไม่ทราบ ห้ามใช้ราคาเดียวแทนทุกตัวเลือกหรืออ้างว่าค่าคอมที่คำนวณได้เป็นรายได้จริง
   - ก่อนย้ายไป `ready-to-post` ต้องสร้างและตรวจ Affiliate link พร้อม Sub ID ของ item ID ที่เลือก รวมถึงเก็บภาพ listing จริงไว้ใน `original/` และตรวจภาพที่สร้างใหม่กับภาพอ้างอิง
   - **ดาวน์โหลด + เปิดดู ref image จริงก่อนเสมอ** — ห้ามเขียน caption โดยอิงจากชื่อสินค้าหรือ search result เพียงอย่างเดียว; ต้องเห็นภาพจริงก่อนจึงจะระบุ product type และ use case ได้ถูกต้อง
   - **ใช้ Read tool อ่าน `.claude/skills/stp-affiliate-caption/SKILL.md` ทุกครั้งก่อนเขียน caption** — Codex ไม่มี Skill system; อ่านไฟล์โดยตรงเพื่อโหลด Default Template V1, Angle selection, Scoring rubric และ Quality gate
   - **CTA** บรรทัดสุดท้าย: `พิกัดสินค้า: <URL>`
   - **Hashtag** 3–6 รายการ รวม `#STPPicks` และ `#ShopeeAffiliate`; วางก่อนบรรทัดพิกัดสินค้า; ห้ามใช้แท็กที่สื่อ claim ที่ไม่มีหลักฐาน
   - **Quality gate:** score ≥ 8.0 ถึงจะ READY; ต่ำกว่า 8.0 ต้องแก้ก่อน save
   - ห้ามมี style label (`[Style A:]` ฯลฯ) ใน caption.txt หรือ post.json — save final clean text เท่านั้น
4. สร้างรูป UGC style (ถ่ายมือถือ casual, ไม่ดู AI) อัลบั้ม 4 รูปต่อโพสต์เสมอ:
   - **ชื่อไฟล์ canonical (บังคับสำหรับทุก package ใหม่):** `01-hero.png`, `02-close-up.png`, `03-wide-angle.png`, `04-context.png` — ใช้ชื่อนี้ใน `generated/`, `annotated/`, `image_paths` และ `image_callouts` เสมอ
   - **อ่าน `image-generation.md` ของ candidate ก่อน gen ทุกครั้ง (บังคับ)** — ไฟล์นี้มีทั้ง (1) input spec ที่ **Claude เขียนไว้ก่อน**: Product shape, Grounding, Scene, 4 shot descriptions รวมถึง camera distance keyword สำหรับ 02/03; และ (2) provenance log ที่ Codex บันทึกหลัง gen; **ถ้าไม่มี shot brief ให้หยุดและแจ้ง STP — Codex ห้ามเขียน brief เอง และห้ามใช้ default แทน brief ที่ขาดหายไป**
   - **Shot brief standard (Claude เขียน, Codex ห้ามแก้):** brief ของ `02-close-up` ต้องมีคำว่า `camera SUBSTANTIALLY closer than 01-hero`; brief ของ `03-wide-angle` ต้องมีคำว่า `camera NOTICEABLY farther back than 01-hero`; shots ที่เสี่ยงสับสน (เช่น static vs. action, face-down vs. screen-side, upright vs. collapsed) ต้องมี explicit negatives ใน brief
   - **เมื่อต้อง REGEN:** ก่อน overwrite ให้ย้ายไฟล์เดิมเข้า `generated/archive/` พร้อมเพิ่ม suffix `_v1`, `_v2` เช่น `generated/archive/01-hero_v1.png` เพื่อเก็บไว้เทียบ; `generated/` ต้องมีแค่ 4 ไฟล์ canonical เสมอ เพราะ QA ตรวจจำนวนไฟล์
   - **01-hero ต้องสื่อ value ได้ก่อนอ่าน caption — ห้าม showroom:** สินค้าที่มีพื้นที่เก็บของที่เห็นชัด (ชั้นวาง, ตู้, กระเป๋า, กล่อง ฯลฯ) ห้ามโชว์ชั้น/ช่อง/พื้นที่ภายในว่างเปล่าทั้งหมด — ให้มีของวางหลวมๆ 2–4 ชิ้นตาม use case จริง (`a few [relevant items] loosely and naturally placed, not neatly arranged, not implying a bundle`); ตัวอย่าง: tool-cart → `wrench, screwdriver, spray can loosely on shelves`; tote-bag → `notebook and water bottle partially inside`; tool-cabinet → `a few tools partially visible in open drawer`; shot 02/03/04 ใช้ judgment ตาม brief ปกติ
   - **บทบาทแต่ละ shot — แต่ละ shot ตอบคำถามคนละข้อของผู้ซื้อ (บังคับทุก product ทุก brief):**
     - `01-hero`: ตอบ **"น่าซื้อไหม — ได้อะไร"** — medium shot เห็นสินค้าเต็มตัว; สินค้าที่มีพื้นที่เก็บของต้องแสดง after state (มีของวางหลวมๆ ตาม use case); สินค้าทั่วไปแสดงในสภาพพร้อมใช้งาน ไม่ใช่ empty showroom
     - `02-close-up`: ตอบ **"ทำมาดีไหม — วัสดุคุณภาพแค่ไหน"** — กล้อง **ใกล้กว่า hero อย่างชัดเจน** โฟกัสรายละเอียดชิ้นเดียว เช่น วัสดุ พื้นผิว โลโก้ กลไก — แสดง **ตัวสินค้าจริงที่ผู้ซื้อได้รับ** ไม่ต้องใส่ของประกอบ ห้ามใช้มุมเดิมกับ hero
     - `03-wide-angle`: ตอบ **"ใหญ่แค่ไหน — เข้ากับ space ฉันได้ไหม"** — กล้อง **ห่างกว่า hero** เห็นฉากรอบข้าง (เฟอร์นิเจอร์ หน้าต่าง พื้น) เพื่อให้ประเมิน scale ได้ — ไม่จำเป็นต้องมีของประกอบเพิ่ม สินค้ายังเด่นชัด
     - `04-context`: ตอบ **"ฉันจะใช้มันยังไงในชีวิตจริง"** — ต้องมี **human element** แสดงให้เห็นว่าสินค้ากำลังแก้ปัญหาหรือส่ง value ให้คนจริงๆ; **default คือ hand/arm only** (`a hand and forearm naturally [action]`) — ห้ามโชว์ใบหน้าหรือคนเต็มตัว ยกเว้นสินค้าที่ต้องสวมใส่หรือพกพาบนร่างกาย (เช่น กระเป๋าสะพาย) ที่อนุญาตให้เห็นถึงไหล่/ลำตัวได้; ต้องต่างจาก hero มากที่สุดในชุด; **ต้องตรงตาม brief ทุกรายละเอียด**; ห้าม gen ภาพ hero ซ้ำในชื่อ context
   - **สายไฟสินค้าไฟฟ้า (บังคับทุก shot สำหรับสินค้าที่ใช้สายปลั๊ก):** แสดงสายไฟในทุกภาพของอัลบั้ม — `power cord visible exiting from [base/back] of the [product], running naturally along the [floor/counter] and off-frame toward an outlet`; ห้ามซ่อนสายไฟ เพราะทำให้สินค้าดูลอยจากความจริง; ระบุตำแหน่งที่สายออก (ฐาน/ด้านหลัง) ตาม per-product brief ใน `image-generation.md`
   - **Package schema ที่ต้องมีตั้งแต่สร้าง post.json:**
     - `package_type`: `"production_qa_pending"` สำหรับ package สินค้าจริง
     - `publish_allowed`: `false` (ระบุ false เสมอ; STP ควบคุมการเผยแพร่ผ่าน Facebook)
     - `caption`: ข้อความเดียวกับ `caption.txt` — เขียนพร้อมกันจากแหล่งเดียว
     - `listing_reference_img_path`: `"original/ref-512.webp"` — **required ตั้งแต่สร้าง**; ต้องเป็น .webp ไม่ใช่ .jpg; QA จะ fail ถ้าขาดหรือ format ผิด
     - `listing_reference_img_url`: URL ต้นทางจาก susercontent — **required**; บันทึกพร้อมกับการดาวน์โหลดไฟล์
   - **ใช้ Codex `image_gen` สำหรับภาพหลัก 4 UGC**; Claude Code ใช้ ChatGPT web ผ่าน Chrome MCP ได้เฉพาะเมื่อทำเบื้องหลังโดยไม่เปิดหรือสลับจอ แต่ Codex image_gen ให้ผลดีกว่า
   - **resize listing reference เป็น max 512×512 ก่อนส่งเข้า `image_gen` ทุกครั้ง** — ใช้ `sips --resampleHeightWidth 512 512 input.webp --out ref-512.webp` (macOS) หรือ Python PIL; ลด input token ~73% โดยไม่กระทบ shape/color/material; บันทึก path ของไฟล์ที่ resize แล้วใน `image-generation.md`
   - **ลำดับ image_gen: สร้าง 01-hero ก่อน 1 call จากนั้นส่ง 02, 03, 04 พร้อมกัน (parallel) ใน 1 ชุด** — ทั้งสี่ call ใช้ ref-512 เป็น reference; ไม่ส่ง hero เป็น reference สำหรับ 02-04
   - Codex: ใช้ `image_gen` พร้อมรูปอ้างอิงที่ resize แล้ว → copy ไฟล์ผลลัพธ์เข้า `output/`
   - ใช้ **Authentic Commercial UGC**: ภาพถ่ายมือถือที่เป็นธรรมชาติ ฉากบ้านสะอาดและสมเหตุสมผล จัดองค์ประกอบให้สินค้าเด่นและมีสัดส่วน/Perspective ที่น่าเชื่อถือ; ไม่ใช้ studio หรือภาพโฆษณาที่จัดฉากเกินจริง
   - **สมดุลฉาก UGC:** ฉากบ้านจริงควรเรียบ สะอาด และมีของประกอบเท่าที่ช่วยให้รู้สึกว่าใช้งานจริง; ให้มีความไม่เป๊ะจากมุมมือถือหรือแสงธรรมชาติเล็กน้อย แต่ไม่รก สกปรก หรือชำรุดหนัก และไม่เนี้ยบสมมาตรจนเหมือนโชว์รูมหรือภาพโฆษณา
   - **สินค้าเป็นจุดสนใจหลักทุกภาพ:** ให้เห็นสินค้าหรือรายละเอียดที่ภาพนั้นตั้งใจสื่อชัดเจนและครบ ไม่ให้ฉากหรือของประกอบแย่งความเด่น; ภาพมุมกว้างยังต้องเห็นสินค้าเด่น ไม่ใช่ภาพห้องที่มีสินค้าเล็กอยู่ในมุม หลีกเลี่ยงการบังคับเปอร์เซ็นต์ขนาดตายตัวจนสัดส่วนสินค้าผิดจริง
   - **ฉากเดียวกันทั้งอัลบั้ม:** ระบุจุดสังเกตของห้อง แสง โทนสี และของประกอบหลักชุดเดียวกันใน prompt ทั้ง 4 ภาพ; เปลี่ยนมุมกล้อง ระยะ หรือรายละเอียดสินค้า ไม่เปลี่ยนห้องหรือสร้างของประกอบใหม่ที่ทำให้ดูเป็นคนละสถานที่
   - **UGC prompt template (บังคับทุก call):** ทุก prompt ต้องมีองค์ประกอบครบ 3 ส่วน:
     1. **Scene authenticity** — ระบุฉากบ้านจริงที่สะอาด น่าเชื่อ และมีของประกอบเฉพาะที่ช่วยบอกการใช้งาน; เพิ่มของประกอบ casual 1–2 ชิ้นที่บอกว่ามีคนอยู่จริง เช่น แก้วน้ำ รีโมต หนังสือ จาน ตะเกียบ (`a few casual everyday objects suggesting the space is lived-in`); ไม่จงใจเพิ่มความรก คราบ หรือของไม่เกี่ยวข้อง
     2. **Camera and physical plausibility** — ใส่ทุก call: `natural smartphone photo, clear product, believable scale and perspective, realistic contact and light, product resting firmly on surface with soft shadow underneath, one-directional natural light from window or single ambient source creating realistic uneven shadows`; ภาพคมในจุดสำคัญ ไม่จงใจทำภาพสั่น เบลอ หรือครอปผิดพลาด
     3. **Negative block** — ใส่ทุก call: `NOT studio lighting, NOT advertising style, NOT artificial clutter, NOT dirt, NOT deliberate blur or camera shake, NOT invented product details, NOT fake logos or promotional text, NOT floating, NOT hovering above surface, NOT unrealistic scale, NOT showroom, NOT interior design magazine photo, NOT CGI, NOT 3D render, NOT perfectly even lighting, NOT symmetrical composition`; รักษาโลโก้และตัวอักษรจริงที่เห็นบนสินค้าอ้างอิง; ห้ามบังคับ % ขนาดสินค้าตายตัว ใช้ `clearly visible, medium shot` แทน
   - **ฉากสินค้าทำความสะอาด:** ภาพรวมต้องสะอาดและน่าใช้ โดยเฉพาะภาพอุปกรณ์ขัดห้องน้ำ; ใช้ห้องน้ำที่ได้รับการดูแล กระเบื้องและยาแนวสะอาด พื้นแห้ง อ่างไม่มีคราบ ฉากรกได้เล็กน้อยแบบบ้านใช้งานจริง แต่ห้ามมีคราบรา คราบหนัก ขยะ หรือความเลอะที่ดูไม่ถูกสุขอนามัย; ให้ตัวสินค้าเด่นและไม่สื่อประสิทธิภาพเกินหลักฐาน
   - ตัวอย่าง prompt: `"UGC smartphone photo of [verified product] in [real home scene with one-directional window light], believable scale and perspective, product resting firmly on surface with soft shadow, realistic uneven shadows. Preserve genuine product marks. NOT studio lighting, NOT advertising style, NOT showroom, NOT CGI, NOT 3D render, NOT perfectly even lighting, NOT symmetrical composition, NOT floating, NOT unrealistic scale, NOT artificial clutter, NOT invented details, NOT fake logos"`
   - หลังได้ภาพเดี่ยว 4 รูป ให้ทำ `combined-preview.png` เป็นตาราง 2×2 ไม่ใส่ข้อความด้วย `scripts/combined_preview.py` สำหรับ QA เท่านั้น
   - **ห้ามสร้าง `combined-preview-with-callouts.png` โดยเด็ดขาด** — เปลือง token image_gen โดยไม่จำเป็น ไม่โพสต์ Facebook และเลิกใช้แล้ว; ถ้า session ก่อนหน้าสร้างไว้ให้ข้ามและไม่ต้องลบ
   - หลัง QA ภาพผ่าน ให้วาง text callout บนรูปทั้ง 4:
     1. เขียน `image_callouts` ลง `post.json`: `{"01-hero.png": [{"text": "คำ1 คำ2 คำ3", "x": 0.5, "y": 0.3}], ...}`; callout 1 ตัวต่อรูป สั้น **2-6 กลุ่มคำ คั่นด้วย space** — เขียนให้ธรรมชาติ ห้ามตัด compound word ด้วย space เพื่อให้ครบ min; ใช้เพียง `x`, `y` สำหรับตำแหน่งข้อความ ค่าอยู่ใน [0, 1]
     2. รัน `python scripts/overlay.py --package <dir>` → ผลลัพธ์ใน `annotated/`
     3. อัปเดต `image_paths` ใน `post.json` ให้ชี้ไปที่ `annotated/` (รูปที่ STP upload ขึ้น Facebook)
   - font ที่ใช้: Sriracha-Regular (`assets/fonts/`); style: pill — พื้นขาวกึ่งโปร่งใส มุมมน text สีเข้ม; ไม่มีเส้นหรือลูกศร
5. ตรวจ Structural QA ก่อน visual review (0 AI tokens):
   - `python scripts/pipeline.py qa --source <package-dir> --check-only` — ตรวจ rule-based ทั้งหมด (item ID, caption, hashtags, CTA, images, metadata) โดยไม่ใช้ AI
   - ถ้า `ok=false` ให้แก้ตาม `failed_checks` ก่อน ไม่ต้องทำ AI visual QA
   - ถ้า `ok=true` ค่อยทำ AI visual/semantic QA (product fidelity, scene, callout readability)
   - สำหรับ test package assembly เพิ่ม `--output output/research/image-tests/<test-name>` (output ต้องอยู่ใต้ `output/research/image-tests/` เท่านั้น)
6. บันทึกจำนวนภาพที่เลือก เหตุผล prompt เครื่องมือ รูปต้นทาง และไฟล์ผลลัพธ์ใน `image-generation.md`
   - ก่อนย้าย package เข้า `output/ready-to-post/` ต้องมีไฟล์ภาพอ้างอิงจริงจาก listing อยู่ใน `original/` อย่างน้อย 1 ไฟล์ และตรวจให้ตรงกับ item ID/listing เดียวกัน; URL หรือ `source.md` อย่างเดียวใช้แทนไฟล์ภาพไม่ได้
   - **ก่อนย้าย package เข้า `ready-to-post/` agent ต้องเปิด affiliate short link ในเบราว์เซอร์ตรวจว่า redirect ไปถึง item ID ที่ถูกต้อง** แล้วบันทึกผลใน `product.json`; ห้ามปล่อยให้ STP ตรวจเอง
   - ระบุไฟล์ภาพอ้างอิงและที่มาไว้ใน `product.json`/`image-generation.md` เพื่อให้ตรวจเทียบภาพที่สร้างได้
   - ถ้ายังเก็บภาพอ้างอิงไม่ได้หรือยังตรวจความตรงของสินค้าไม่ได้ ให้คง package ไว้ใน `output/research/02-candidates/` และห้ามระบุสถานะ ready หรืออ้างว่าผ่านการตรวจ fidelity
7. แยกไฟล์ตามสถานะงาน:
   - เก็บ candidate ที่ผ่านเงื่อนไขภาพอ้างอิงแล้วใต้ `output/research/02-candidates/YYYY-MM-dd/<item-id>-<product>/` โดยใช้ **วันโพสต์เป้าหมาย** ตามเวลา `Asia/Bangkok` ไม่ใช้วันที่เริ่มค้นข้อมูล; ถ้าข้อมูลในโฟลเดอร์เดิมมีการอัปเดตให้แก้ในโฟลเดอร์เดิม และตรวจ item ID ซ้ำข้ามทุกโฟลเดอร์วันที่ก่อนสร้างใหม่
   - `ready-to-post` ที่กำหนดรอบแล้วใช้ชื่อ `YYYY-MM-dd_HHmm-<product>` ตามเวลาโพสต์ (`Asia/Bangkok`); หาก package พร้อมแต่ยังรอรอบ ให้เก็บใน `ready-to-post/pending-slot/<item-id>-<product>/` แล้วค่อยย้ายเป็นชื่อแบบมีวัน/เวลาเมื่อจัดรอบสำเร็จ
   - `research/02-candidates` เก็บเฉพาะสินค้าที่ยังไม่เคยทำ package และไม่ซ้ำกับ item ID ใน candidate/ready/published; ก่อนเพิ่มต้องตรวจ DB และโฟลเดอร์เหล่านี้
   - เมื่อเลือก candidate ไปทำ package แล้ว ให้ย้ายบันทึก candidate ไป `research/00-archive/` พร้อมเหตุผล ไม่เก็บสำเนาซ้ำใน candidates; สินค้าที่ทำเสร็จแล้วหรือใช้ต่อไม่ได้ให้ archive พร้อมเหตุผลเช่นกัน
   - `output/research/spare/` — package ที่ gen รูปครบแล้วแต่ไม่ผ่าน mass market criteria (niche/ราคาเกิน); เก็บไว้ใช้ถ้ามีโอกาสหรือ STP ต้องการทดลอง niche
   - สินค้าที่กำลังคัดเลือก/ยังยืนยัน listing หรือ affiliate link ไม่ครบ: `output/research/02-candidates/YYYY-MM-dd/<item-id>-<product>/`
   - package ที่ทำแล้วแต่รอ QA ของภาพหรือ variant: `output/research/03-qa-pending/YYYY-MM-dd_HHmm-<product>/`; ห้ามส่งให้ STP ตั้งเวลา และย้ายไป `ready-to-post` เฉพาะเมื่อผ่านทุกข้อ
   - package ที่ผ่าน QA รอ STP ตั้งเวลาใน Facebook: `output/ready-to-post/`
   - package ที่ STP ตั้งเวลาใน Facebook แล้ว รอโพสต์จริง: `output/scheduled/` — Agent ย้ายจาก ready-to-post → scheduled เมื่อ STP แจ้งว่าตั้งแล้ว
   - package ที่โพสต์แล้ว: `output/published/`
   - งานทดลองภาพ: `output/research/image-tests/`
   - หลัง STP แจ้งว่าโพสต์เผยแพร่จริงแล้ว ให้อัปเดต DB/posting log และย้าย package จาก `scheduled/` ไป `published/`; ถ้ายังไม่มี URL/ID ให้บันทึกว่าได้รับแจ้งจาก STP และเว้นค่าที่ไม่ทราบไว้
8. เมื่อ package ของวันครบ 3 รอบและผ่าน QA ให้ Agent ส่ง package พร้อมลำดับภาพ 4 รูปแก่ STP; STP ตั้งเวลาใน Facebook สำหรับ 07:00, 12:00 และ 21:00 (`Asia/Bangkok`) แล้วแจ้ง Agent; Agent ย้าย package จาก `ready-to-post/` → `scheduled/` ทันทีที่ STP แจ้ง
9. STP ตรวจ scheduled post ใน Facebook ก่อนแต่ละเวลาที่เผยแพร่ หากพบผิดให้แก้หรือยกเลิกใน Facebook; หลัง STP แจ้งผลว่าโพสต์จริงแล้ว Agent ย้าย package จาก `scheduled/` → `published/` และบันทึก URL/เวลา/สถานะ

## Daily posting cadence
- เตรียมสินค้าไม่ซ้ำกัน 3 รายการต่อวัน เพื่อทำ post package ให้ครบ 3 รอบ: 07:00, 12:00 และ 21:00 ตามเวลาไทย (`Asia/Bangkok`)
- จัดสินค้า 1 รายการต่อ 1 รอบ และระบุรอบที่ตั้งใจไว้ใน package/ข้อมูลโพสต์ เพื่อให้ STP ตรวจ scheduled post ได้ง่าย
- เลือกจาก listing ที่ตรวจสอบข้อมูลและ affiliate link/commission ได้จริง; หลีกเลี่ยงสินค้าซ้ำกันในวันเดียวกัน และตรวจสถานะก่อนนำสินค้าที่เคยอยู่ในคิวกลับมาใช้
- Agent เตรียม package ที่ผ่าน QA ให้ครบ 3 รอบ; STP ตั้งเวลาและตรวจ scheduled posts ใน Facebook

รายละเอียดและความต่างของแต่ละเครื่องมืออยู่ใน `templates/image_generation.md`

## Image album requirements
- อัลบั้มต้องเป็นภาพแยกเต็มเฟรม 4 ภาพเสมอ ห้ามใช้ collage แทนภาพหลัก; รูปที่ 1 เป็น Hero เห็นสินค้าเต็มและชัดในฉาก UGC ส่วนรูปที่ 2–4 เปลี่ยนมุมกล้อง/ระยะ/รายละเอียดที่มีหลักฐาน โดยไม่สร้างคุณสมบัติใหม่เพียงเพื่อให้ครบจำนวน
- ทำภาพรวม QA 1 ภาพด้วย `scripts/combined_preview.py` → `combined-preview.png` (2×2 ไม่มีข้อความ); ไม่ต้องสร้าง `combined-preview-with-callouts.png` — ไม่โพสต์ Facebook และเปลือง token image_gen โดยไม่จำเป็น
- เก็บ `combined-preview.png` แยกจากภาพหลักและไม่ใส่ในลำดับอัปโหลดอัลบั้ม Facebook
- ก่อนส่งให้ HM ตรวจว่ามีไฟล์ที่สร้างใหม่ครบ 4 ไฟล์ ลำดับใน `post.json` ตรงกับลำดับที่จะอัปโหลด และรูปแรกเป็น Hero; ถ้าภาพใดไม่ผ่าน QA ให้แก้ภาพนั้นก่อน ห้ามใช้ภาพ listing เติมจำนวน
- คุมฉากให้อยู่ในห้อง/สถานที่เดียวกัน โดยใช้จุดสังเกตฉาก แสง และโทนสีชุดเดียวกันตลอดอัลบั้ม เปลี่ยนมุมกล้อง ครอป หรือมุมสินค้าแทนการย้ายฉาก
- ถ้ามีคนหรือสัตว์ซ้ำในหลายภาพ ต้องเป็นตัวเดิมที่จำแนกได้จากลักษณะเดิม เช่น สี/ลายขนและใบหน้า เปลี่ยนได้เฉพาะท่าทางหรือมุมภาพ
- รักษารูปร่าง สี วัสดุ และรายละเอียดที่เห็นได้ของสินค้าให้ตรงกับภาพอ้างอิง ห้ามเติมคุณสมบัติที่ไม่มีหลักฐาน
- สำหรับสินค้าทำความสะอาด ให้ใช้ฉากบ้านจริงที่สะอาดและน่าใช้; ห้องน้ำ กระเบื้อง ยาแนว อ่างต้องได้รับการดูแลและพื้นแห้ง หลีกเลี่ยงคราบรา คราบหนัก ขยะ และความเลอะที่ดูไม่ถูกสุขอนามัย; ไม่สร้างภาพก่อน/หลังหรือสื่อประสิทธิภาพเกินข้อมูลสินค้า
- ใช้รูป reference (ทั้งรูป listing และรูปจริงจากผู้ใช้) เพื่อยึดตัวสินค้าเท่านั้น ห้ามคัดลอกหรือสร้างฉาก พื้นหลัง มุมกล้อง และองค์ประกอบภาพให้เหมือนรูป reference; สร้างฉาก UGC ใหม่ตามโจทย์ และคุมฉากให้นิ่งตลอดอัลบั้ม หาก STP ระบุเวลาหรือบรรยากาศ เช่น กลางคืน ให้ใช้ตามนั้น
- ถ้ามีเหตุผลจำเป็นต้องใช้หลายฉาก ให้บันทึกเหตุผลไว้ใน `image-generation.md`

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

## Experiments

Active experiments อยู่ใน `experiments/` — อ่านก่อนเลือกสินค้าเพื่อดูว่ามี pilot ที่กำลังรันอยู่หรือไม่

| File | สถานะ | ช่วงวันที่ |
|------|-------|-----------|
| [first-sale-pilot.md](experiments/first-sale-pilot.md) | Planned | 11–12 ธ.ค. 2026 |

ถ้า pilot ยังรันอยู่ในช่วงวันที่ที่ระบุ ให้ใช้ mode และ filter ตามที่ระบุในไฟล์ทดลองแทน Normal Mode

## Engineering
- ทำตาม pattern ที่มีอยู่ใน repo
- Naming ตาม convention ของภาษานั้นๆ
- คำนึงถึง clean code, security
- Test ก่อน commit
