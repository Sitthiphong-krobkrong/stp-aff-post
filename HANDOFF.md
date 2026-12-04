# Handoff: STP Affiliate Post Generator

## Ideas to explore

- **Token drain investigation** — ยังไม่รู้ว่า sequential package ช่วยได้แค่ไหน ต้องพิสูจน์ก่อน:
  1. **เช็ค parallel** — ดู timestamp ใน `image-generation.md` แต่ละ package; ถ้าช่วงเวลาซ้อนกัน = parallel (เจอแล้ว: ZAMOTO 20:25–20:35 กับ MODOFO 20:27–20:35 รันพร้อมกัน)
  2. **เช็คว่า image อยู่ใน context ไหม** — ให้ Codex รัน session ใหม่แบบ sequential 1 package ดู context meter ว่าพุ่งหลัง gen รูปแรกหรือสะสมไปเรื่อยๆ
  3. **เช็ค fix ที่รู้แน่** — ลบ `combined-preview-with-callouts.png` ออก (5→4 calls/package = -20% ทันที); Codex ยังสร้างอยู่ทั้งที่ rule บอกเลิกแล้ว — ต้องเน้นใน AGENTS.md

- **Text overlay บนแต่ละรูปที่โพสต์** ✅ ตัดสินใจแล้ว รอ implement:
  - Codex gen 4 UGC clean → Pillow overlay text callout ทั้ง 4 → โพสต์ Facebook 4 รูป (มี text)
  - ไม่เพิ่ม image_gen call เลย (Pillow ฟรี)
  - style: callout ภาษาไทย casual สั้น 2–5 คำ + ลูกศรชี้จุด เหมือน `output/แนวทาง.png`
  - callout text: Agent เขียนจากคุณสมบัติที่ verify แล้ว บันทึกลง `image-prompts.md` ตอนเตรียม package
  - ราคาแปะไม่ได้ตาม rule
  - **งานที่ต้องทำ:** สร้าง/ปรับ `scripts/overlay.py` ให้รองรับ 4 callouts per image + อัปเดต rule CLAUDE.md / AGENTS.md / MEMORY.md + เพิ่ม callout fields ใน image-prompts.md template

---

## อัปเดต QA วันที่ 5 ธ.ค. — 4 ธ.ค. 2026

- ย้ายกระจก ZAMOTO รอบ 07:00 และแก้ว TYESO รอบ 18:00 ไป `output/research/qa-pending/` พร้อม `post.json` และภาพอัลบั้ม 4 ใบ; **ยังห้ามส่งตั้งเวลา** เพราะยังไม่ได้เปิด short link ตรวจในเบราว์เซอร์รอบสุดท้ายและยังต้องยืนยันราคาของ variant ที่เลือกกับอัตราค่าคอม
- ภาพแก้ว Hero และมุมกว้างรุ่นแก้ไขมีโลโก้ TYESO ตาม reference; แคปชันตัดข้อความเรื่องระยะเวลาเก็บเย็น/น้ำไม่เกาะที่ยังไม่มีหลักฐาน
- ขาตั้งรอบ 12:00 ยังอยู่ candidate: แก้แบรนด์เป็น **MODOFO** ตามภาพ listing และ scrape แล้ว แต่ค่าคอมปัจจุบันยังไม่ยืนยัน; scrape วันที่ 28 พ.ย. แสดง 10% ที่ราคา ฿179 = ฿17.90 ซึ่งต่ำกว่าเกณฑ์ ฿20 หากยังเป็นอัตราปัจจุบัน
- หน้า Affiliate ที่ตรวจจากโปรไฟล์ `Stp (Stp.picks.014)` แสดงกระจก `฿559 / ขายได้ 4พัน+ / ค่าคอม 11%` และแก้ว `฿424 / ขายได้ 9พัน+ / ค่าคอม 12%`; ตัวเลข `81% ลด` และ `46% ลด` คือส่วนลด ไม่ใช่ค่าคอม. ค่าคอมประมาณที่ราคา offer คือ ฿61.49 และ ฿50.88 ตามลำดับ ไม่ใช่รายได้จริงหรือราคาของ variant ที่เลือก
- ลบ estimate ค่าคอมที่คำนวณผิดจาก candidate วันที่ 5–7 ทั้ง 9 รายการ; วันที่ 6–7 จึงต้องยืนยันค่าคอมใหม่ก่อนเลือกสินค้า
- CLI redirect recheck ผ่านทั้งสาม item ID หลังเพิ่มการรองรับ URL Shopee แบบ `/opaanlp/<shop>/<item>` ใน `scripts/verify_link.py`; **CLI ไม่แทน browser gate** ก่อน ready-to-post
- `pipeline.py status` แสดง `QA Pending` แล้ว และ dedup รวม item ID/ชนิดสินค้าจาก `qa-pending` เพื่อไม่ให้คิวสร้างสินค้าซ้ำหลังย้ายจาก candidates
- Browser inventory connector ใช้งานไม่ได้ แต่ Chrome UI พบหน้าต่าง Affiliate ในโปรไฟล์ STP Picks และหน้าต่างงาน `Sitthiphong (famecwk12)` แยกกัน; การสลับหน้าต่างระหว่างตรวจทำให้การค้นค่า MODOFO ไม่สำเร็จ จึงหยุดไม่เปลี่ยนสถานะเป็น ready

---

## พักงานหลังสร้างภาพ candidates วันที่ 5 ธ.ค. — 3 ธ.ค. 2026

- STP ขอให้ทำเฉพาะวันที่ 5 แล้วพัก; candidates วันที่ 6–7 ยังไม่ได้เริ่มสร้างภาพในรอบนี้
- วันที่ 5 มีภาพ UGC แยก 4 ใบ + `combined-preview.png` + `combined-preview-with-callouts.png` ครบ 3 สินค้าในโฟลเดอร์ candidate เดิม:
  - 07:00 `22642838494-zamoto-led-mirror`
  - 12:00 `57100805536-modafo-selfie-stick`
  - 18:00 `20385393992-tyeso-thermal-cup`
- แต่ละโฟลเดอร์มี `image-generation.md` ระบุ source, provider, prompt และลำดับภาพ; ตรวจว่าไฟล์ทั้ง 6 เปิดได้และความละเอียดอย่างน้อย 1080 พิกเซล
- ยังเป็น **candidate รอ final image/variant QA**; ยังไม่ประกอบหรือย้ายไป `ready-to-post/` ของวันที่ 5
- ภาพแก้วไม่มีหลอด เพราะ reference แสดงฝายกสำหรับดื่ม ไม่ได้แสดงหลอด; ใช้แก้วสีดำฉากโต๊ะเดียวกันทั้งอัลบั้ม
- ขาตั้งมือถือคัดภาพรีโมทที่มีปุ่มเกินและภาพมุมหน้าซ้ำออก เก็บไว้ใน `generated/superseded/`; ก่อนทำ package ตรวจชื่อแบรนด์ MODAFO/MODOFO จากต้นทางอีกครั้ง
- งานต่อเมื่อ STP ให้เริ่ม: ตรวจ fidelity/variant/แคปชันทั้ง 3 ชุด แล้วประกอบ package รอบ 07:00, 12:00, 18:00 หากผ่าน QA

---

## อัปเดต 3 ธ.ค. 2026 (session ต่อ)

### สถานะปัจจุบัน

**Dec 4 — READY ✅** (3 packages ใน `output/ready-to-post/`)
- 07:00 → `2026-12-04_0700-boucle-sofa` (โซฟา Boucle ขนแกะ)
- 12:00 → `2026-12-04_1200-lint-remover` (KENTO LITE เครื่องตัดขุยผ้า)
- 18:00 → `2026-12-04_1800-makeup-organizer` (กล่องจัดระเบียบลายจุด)
- ทุก package: ภาพ UGC 4 ใบ + caption + affiliate link + verified redirect ✅
- **รอ STP ตั้งเวลาใน Facebook** ที่ 07:00, 12:00, 18:00

**Dec 5-7 — Candidates พร้อมส่ง Codex** (`output/research/candidates/2026-12-0{5,6,7}/`)
- Dec 5: ZAMOTO LED Mirror (07:00), MODAFO Selfie Stick (12:00), TYESO Thermal Cup (18:00)
- Dec 6: Kades Soft Kettlebell (07:00), MOTOTEC Phone Mount (12:00), Botare Tissue 20pk (18:00)
- Dec 7: RAMAX PowerBank 30000mAh (07:00), MOTOTEC Balaclava (12:00), Wall Tissue Box (18:00)
- ทุก candidate: image-prompts.md + caption.txt + affiliate link verified ✅
- **Codex ต้องสร้างภาพ UGC 4 ใบต่อ item** (อ่าน image-prompts.md ใน candidate folder)
- หลัง Codex gen ภาพ: move to `output/ready-to-post/YYYY-MM-DD_HHmm-<product>/`

---

## อัปเดต 3 ธ.ค. 2026 เวลา 18:33 ICT

- STP แจ้งว่าถังขยะมีล้อ item `41728392854` โพสต์แล้ว; ย้าย package ไป `output/published/2026-12-03-wheeled-trash-bin/`, อัปเดต `post.json`/`product.json`/`posting-log.md` และ DB (`products.id=80`, `posts.id=26`, `status=published`)
- เวลาเผยแพร่จริง, Facebook URL และ post ID ยังไม่ทราบ; `posts.posted_at` เป็น `NULL` และ `fb_post_id` ว่าง การแจ้งของ STP ไม่ใช่การตรวจ Facebook โดยตรง
- งานวันที่ 4 ธ.ค. ยังค้างตามหัวข้อถัดไป และ Shopee Affiliate ในโปรไฟล์ STP Picks ยังต้องเข้าสู่ระบบก่อนตรวจ offer และสร้างลิงก์
- หลัง STP ทักเรื่องเปิดหน้าจอ ปรับ shared workflow ให้เริ่มจาก `pipeline.py status` และข้อมูลในเครื่องก่อน; browser ใช้เมื่อถึงขั้นตรวจ offer สด/สร้างลิงก์/ตรวจ redirect เท่านั้น

---

## รับช่วง 3 ธ.ค. 2026 เวลา 18:11 ICT

- โปรไฟล์ Chrome ที่ควบคุมได้คือ `Stp (Stp.picks.014)` แต่ `affiliate.shopee.co.th/` แสดงหน้าเข้าร่วม และเมื่อกดต่อพาไป `shopee.co.th/buyer/login`; ยังไม่มี session Affiliate ที่ใช้ตรวจ offer หรือสร้างลิงก์ได้
- รอบ 18:00 ของวันนี้ผ่านแล้ว ถังขยะยังอยู่ `output/ready-to-post/2026-12-03_1830-wheeled-trash-bin/` และ metadata ระบุ 18:30; ไม่มีหลักฐานจาก Facebook หรือ STP ว่าตั้งเวลาหรือโพสต์แล้ว ห้ามย้ายไป published โดยเดา
- โซฟา item `20123908637` ย้ายไป `output/research/candidates/2026-12-02/20123908637-boucle-sofa/` ตามวันที่เริ่มค้นในกติกา `AGENTS.md` ปัจจุบัน; วันโพสต์เป้าหมายยังเป็น 4 ธ.ค. รอบ 07:00 โซฟายัง blocked เพราะไม่มี offer และ Affiliate link ที่ยืนยันแล้ว
- วันที่ 4 ธ.ค. ยังไม่มี package ผ่าน QA ทั้ง 3 รอบ และยังขาดสินค้าสำหรับ 12:00 กับ 18:00; DB pool ที่ยังไม่ใช้ 6 รายการไม่มีลิงก์ Affiliate และส่วนใหญ่ซ้ำหรือใกล้ประเภทที่โพสต์แล้ว
- ปรับ `pipeline.py prepare` ให้เก็บข้อมูลอัตโนมัติใต้ `research/scrapes/` และระบุสถานะรอตรวจด้วยคน; `assemble` ปฏิเสธ handoff ที่ยังไม่ผ่าน gate; ปรับเวลาเป็น 07:00/12:00/18:00 และแก้ผลตรวจลิงก์ขนานให้คงลำดับ input
- งานถัดไปเมื่อ Shopee login ได้: ตรวจ exact offer ของโซฟาและตัดสินความซ้ำกับ beanbag; สร้าง Affiliate link/Sub ID และเปิดตรวจปลายทาง; หาอีก 2 สินค้าคนละประเภทพร้อมภาพ listing จริง แล้วทำภาพ/QA ก่อนส่ง STP

---

## สถานะล่าสุด — 3 ธ.ค. 2026 (session popยาวช่วงบ่าย)

### โพสต์ 3 ธ.ค. 2026 (วันนี้)
- **07:00** digital-scale-cartoon — โพสต์แล้ว `output/published/2026-12-03-digital-scale-cartoon/`
- **12:00** camping-lamp-k22 — โพสต์แล้ว `output/published/2026-12-03-camping-lamp-k22/`
- **18:00** wheeled-trash-bin — `output/ready-to-post/2026-12-03_1830-wheeled-trash-bin/` รอ STP ตั้งเวลา

### โพสต์ 4 ธ.ค. 2026 (พรุ่งนี้) — **ยังขาดครบ 3 รอบ**
- **07:00** โซฟา Boucle item `20123908637` อยู่ที่ `output/research/candidates/2026-12-02/20123908637-boucle-sofa/`
  - มีภาพ UGC draft 4 ใบ + combined preview แล้ว
  - **blocked**: ยังไม่มี affiliate link, ยังไม่ verify offer/commission จากต้นทาง → ห้ามย้ายเข้า ready-to-post
- **12:00, 18:00** ยังไม่มีสินค้า — ต้องหาใหม่

### การเปลี่ยนแปลง session นี้
- เวลาโพสต์เปลี่ยนเป็น **07:00, 12:00, 18:00** (จากเดิม 07:00, 12:00, 18:00)
- เพิ่ม `MEMORY.md` ใน repo — shared memory ระหว่าง Claude + Codex; ทั้งสอง agent อ่านทุก session
- `combined_preview.py` ตัดให้เหลือแค่ plain grid; **combined-preview-with-callouts ให้ Codex `image_gen` สร้าง**
- rule: เมื่อแก้ไข rule ใดๆ ต้องอัปเดต AGENTS.md + CLAUDE.md + MEMORY.md พร้อมกันเสมอ

### งานถัดไป
1. Unblock โซฟา: เข้า Shopee affiliate verify offer → generate link + Sub ID → ตรวจ redirect
2. หาสินค้าใหม่ 2 ชิ้นสำหรับ Dec 4 รอบ 12:00 และ 18:00
3. ตั้งเวลา wheeled-trash-bin รอบ 18:00 วันนี้ใน Facebook (STP)

---

## พักงานวันที่ 4 ธ.ค. 2026 — อัปเดต 3 ธ.ค. (เดิม)

STP ขอพักงานเตรียมโพสต์ไว้ที่ handoff ก่อน วันโพสต์เป้าหมายคือ **2026-12-04** ตามเวลา `Asia/Bangkok` ต้องมี 3 รอบ (07:00, 12:00, 18:00) แต่ **ยังไม่มี package ที่ผ่าน QA สำหรับวันนั้น** อย่าส่งให้ตั้งเวลา Facebook และอย่าอ้างว่าโพสต์ครบ

### สิ่งที่ทำแล้ว

- รัน `python3 scripts/pipeline.py status`: handoff วันที่ 4 มีสินค้า 1 รายการ; DB มี pool ที่ยังไม่ใช้ 6 รายการ แต่รายการเหล่านี้ไม่มีลิงก์ Affiliate และตัวกรองชื่อมองว่าซ้ำ/ใกล้กับสินค้าที่ใช้แล้ว จึงยังเติมอีก 2 รอบจากข้อมูลในเครื่องไม่ได้
- โซฟา item `20123908637` วางไว้ที่ `output/research/candidates/2026-12-04/20123908637-boucle-sofa/` สำหรับรอบ 07:00; วันที่ในโฟลเดอร์นี้คือ **วันที่ตั้งใจโพสต์** ตามคำแก้ล่าสุดของ STP เพื่อจัดงานเตรียมล่วงหน้า วันที่เริ่มทำ handoff จริงคือ 2 ธ.ค. 23:11 ICT และวันที่ snapshot ใน DB คือ 28 พ.ย. สองวันที่หลังไม่ใช่ชื่อโฟลเดอร์ของงานชุดนี้
- เก็บภาพอ้างอิง `original/img-0.webp`, ทำ UGC ภาพเดี่ยว 4 ไฟล์ใน `generated/01-hero.png` ถึง `04-room-view.png` และทำภาพเสริมรวม 4 ช่อง `generated/combined-preview-with-callouts.png` ตามตัวอย่าง `output/แนวทาง.png`; ภาพรวมเป็น preview เท่านั้น ไม่ใช่ภาพที่ 5 ในอัลบั้ม
- แก้ร่างแคปชันที่เคยเรียกโซฟาว่า “หมอน”; รายละเอียดภาพและที่มาบันทึกใน `image-generation.md` และ `research-note.md`
- `output/.handoff/handoff-2026-12-04.json` เปลี่ยนสถานะเป็น `blocked_missing_verified_offer_and_link` แทน `ready_for_image_gen`; `python3 scripts/verify_link.py --handoff ...` ให้ `FAIL: empty link` ตามจริง
- ตรวจว่าไฟล์ภาพเดี่ยว 4 รูป ภาพรวม และภาพอ้างอิงมีอยู่ครบ และ path ใน `product.json` กับ handoff ชี้ถูกหลังย้ายโฟลเดอร์

### ข้อที่ยังไม่ผ่าน

1. โซฟาไม่มี Affiliate short link; Sub ID ที่บันทึกเป็นเพียงรหัสที่เตรียมไว้ ยังไม่ได้ฝังในลิงก์และยังตรวจ redirect ไป item ID ไม่ได้
2. ยังไม่ได้ยืนยันว่า offer กับ listing เป็น item ID เดียวกัน, ขนาด/variant, ราคา, ยอดขาย และค่าคอมช่องทางโซเชียลมีเดียจากต้นทาง; ตัวเลขใน DB เป็น snapshot เก่า ห้ามใช้เป็นตัวเลขปัจจุบันหรือคำนวณรายได้ต่อออเดอร์
3. ต้องตัดสินว่าประเภทโซฟานี้ใกล้กับ beanbag ที่โพสต์แล้วเกินไปหรือไม่ แล้วตรวจภาพที่สร้างกับ listing/variant จริงก่อนผ่าน QA
4. ยังขาดสินค้าอีก 2 รายการที่ไม่ซ้ำ พร้อม offer, ภาพอ้างอิง, Affiliate link/Sub ID, อัลบั้ม 4 รูปและ QA สำหรับรอบ 12:00 และ 18:00

`scripts/pipeline.py prepare` อ่าน DB และตรวจลิงก์ด้วย CLI โดยไม่เปิด Chrome แต่ไม่ได้ดึง offer ใหม่เอง และโค้ดปัจจุบันยังสร้าง handoff `ready_for_image_gen` แม้ตรวจลิงก์ไม่ผ่าน ห้ามใช้ status นั้นแทน QA กติกา `AGENTS.md` ปัจจุบันยังเขียนให้ตั้งชื่อ candidate ตามวันเริ่มค้น ขัดกับคำแก้ล่าสุดของ STP ที่ให้จัดงานเตรียมล่วงหน้าตามวันโพสต์; ต้องปรับเอกสาร/ตัวช่วยให้ตรงกันเมื่อกลับมาทำต่อ

ไฟล์ใต้ `output/` ถูก `.gitignore` จึงเป็นงานในเครื่อง ไม่ได้อยู่ใน commit นี้ ผู้รับช่วงต้องใช้ workspace เดิมหรือขอส่งไฟล์ภาพแยกก่อนทำต่อ

---

## สถานะล่าสุด — 2026-12-01 (อัปเดต 17:01 ICT)

ให้ยึดหัวข้อนี้เป็นสถานะปัจจุบัน ส่วน snapshot วันที่ 27 พ.ย. ด้านล่างเป็นประวัติเดิม

### โพสต์ 1 ธ.ค. 2026 (วันนี้)
- 07:00 Bean Bag — โพสต์แล้ว `output/published/2026-12-01-beanbag-lounger/`
- 12:00 CIVAGO แก้วกาแฟ — โพสต์แล้ว `output/published/2026-12-01-civago-coffee-mug/`
- 18:00 Milin Clean Spray — ยังอยู่ `output/ready-to-post/2026-12-01_1830-milin-clean-spray/`; ยังไม่ได้ยืนยันว่าโพสต์

### โพสต์ 2 ธ.ค. 2026 (พรุ่งนี้) — มี package แต่ QA ยังไม่ครบ
3 packages อยู่ใน `output/research/qa-pending/` พร้อมภาพ UGC 4 รูปต่อชุด โดยรูปแรกเป็น Hero; ยังไม่ส่งให้ STP ตั้งเวลาจนกว่าการตรวจ variant และภาพจะครบ:

| รอบ | สินค้า | Item ID | Affiliate Link | Sub ID | ค่าคอม |
|-----|--------|---------|----------------|--------|--------|
| 07:00 | Aimi กล่องเก็บเสื้อผ้า | `42254687451` | `https://s.shopee.co.th/5AuTjOjzku` | `STPPicks-AimiClothesBoxFB20261202` | 12% (~15.12) |
| 12:00 | Rele ที่คว่ำจาน | `25379487292` | `https://s.shopee.co.th/3g5fwcXkph` | `STPPicks-ReleDishRackFB20261202` | 11% (~74.69) |
| 18:00 | Tiny Decor ตะกร้าลวด | `24648232651` | `https://s.shopee.co.th/7VIOVirpnU` | `STPPicks-TinyParcelBasketFB20261202` | 12% (~7.08) |

แต่ละ package มี:
- `caption.txt` — caption ภาษาไทย casual พร้อมลิงก์
- `post.json` — metadata ครบ (item ID, Sub ID, link, time slot)
- `generated/01-hero.png, 02-angle.png, 03-*.png, 04-*.png` — ภาพ UGC style 4 รูปอัลบั้ม ลำดับจริงใน `post.json`
- `original/listing-reference.jpg` — ภาพอ้างอิงจาก listing (ห้ามโพสต์)
- `image-generation.md` — provenance ของภาพ

**Image style:** UGC (User Generated Content) — ถ่ายมือถือ casual ไม่ดู AI; STP เลือกใช้สไตล์นี้ถาวร

### Candidates (research data)
บันทึก candidate ของ 3 สินค้านี้เริ่มค้น 30 พ.ย. และย้ายไป `output/research/archive/` หลังสร้าง package แล้ว เพื่อไม่ให้ item ID ซ้ำใน active candidates; ภาพทดลองเดิมเก็บเป็นประวัติ:
- `hero.png` — ภาพเดิมจาก Codex
- `tone1-3.png` — professional variants (Studio/Lifestyle/Moody)
- `ugc-1-3.png` — UGC variants เดิม (ตรวจที่ `image-generation.md` ของ package ว่าภาพใดถูกเลือกใช้)

### Pending checks
- `affiliate_link_destination_check`: `product.json`/`post.json` บันทึกว่า verified ทั้ง 3 เมื่อ 1 ธ.ค. 09:21 ICT; รอบนี้ยังไม่ได้เปิดตรวจใหม่
- `offer_variant_check`: pending ทั้ง 3 — ราคาและค่าคอมอาจต่างตาม variant ที่เลือก
- Image QA: มี 4 ภาพต่อ package และเก็บ provenance แล้ว; ยังต้องยืนยันความตรงกับ variant/โครงสินค้าจาก Affiliate offer ก่อนถือว่าผ่าน QA
- Facebook scheduling: ยังไม่ได้รับหลักฐานว่าตั้งเวลา 3 รอบ; STP ทำทั้งการตั้งเวลาและตรวจ scheduled post ผ่าน Facebook
- 17:01 ICT: เปิด Chrome profile `Stp (Stp.picks.014)` เข้า Shopee Affiliate dashboard ได้ แต่หน้า exact offer ของ Tiny Decor และหน้ารายการ offer หลังย้อนกลับแสดงหน้าว่าง จึงยังยืนยัน variant สดไม่ได้; อย่าเลื่อน package ออกจาก `qa-pending` จากข้อมูล snapshot เดิม

### Pending: Sub ID format
- STP ชี้ว่า Sub ID มีรูปแบบเฉพาะ ยังไม่ได้ตกลงมาตรฐาน
- รูปแบบที่ STP ใช้จริง (Bean Bag): `FB{YYMMDD}{item_id}` เช่น `FB26120124587716151`
- รูปแบบจาก script `sub_id.py`: `STPPicks-{Product}FB{YYYYMMDD}`
- packages พรุ่งนี้ใช้ format จาก script อยู่ — **ต้องถาม STP ว่าจะใช้แบบไหนเป็นมาตรฐาน แล้วอัปเดต script + packages ให้ตรงกัน**
- ถ้าเปลี่ยน format ต้องสร้าง affiliate link ใหม่ใน Shopee dashboard ด้วย (Sub ID ฝังใน link ตอนสร้าง)

### งานถัดไป
1. **ตกลง Sub ID format** กับ STP แล้วอัปเดต `scripts/sub_id.py` + packages
2. เมื่อ QA ผ่านแล้ว STP ตั้งเวลาโพสต์ Facebook 3 รอบผ่าน Meta Business Suite (copy caption + อัปโหลดภาพ UGC 4 รูปตาม `post.json`) แล้วตรวจ scheduled post ใน Facebook
3. เตรียม candidates สำหรับ 3 ธ.ค. 2026
4. ปิด background HTTP server port 8899 (PID 64243) ถ้ายังทำงานอยู่

---

## Snapshot เดิม (2026-11-27)

ตารางด้านล่างเป็นบันทึกจากวันที่ 27 พ.ย. 2026 ไม่ใช่สถานะล่าสุด; ให้ยึด `output/ready-to-post/`, `output/published/` และ DB ปัจจุบันเป็นหลัก

Flow ทำครบ 1 รอบแรกสำเร็จแล้ว — SCRAPE → SELECT → CAPTION → IMAGE → PACKAGE

### สิ่งที่ทำเสร็จแล้ว

| Step | Status | รายละเอียด |
|------|--------|------------|
| SCRAPE | Done | ดึง 19 สินค้าจาก Shopee affiliate dashboard (Batch #5) |
| SELECT | Done | เลือก Seagull Mini Food Chopper (comm 17%, sales 10K+, score สูงสุด) |
| CAPTION | Done | เขียน caption ภาษาไทย casual + affiliate link |
| IMAGE | Done | ChatGPT DALL-E gen รูปใหม่ 1536x1024 (2.8MB) |
| PACKAGE | Done | `output/2026-11-27-seagull-food-chopper/` พร้อม review |

### Post ที่สร้างแล้ว (ใน DB)

| Post # | Product | Status | มี Link | มีรูป |
|--------|---------|--------|---------|-------|
| #5 | Seagull Food Chopper | draft | Yes | Yes (generated) |
| #6 | P&P แผ่นลับเล็บแมว | ready | Yes | Yes (generated) |
| #7 | โคมไฟข้างเตียง | draft | No | No |

**Snapshot ณ วันที่เขียน:** Post #5 และ #6 เคยพร้อม review — แพ็กเกจปัจจุบันของ Seagull อยู่ใน `output/ready-to-post/2026-11-27-seagull-food-chopper/`; แพ็กเกจแผ่นลับเล็บอยู่ใน `output/published/2026-11-27-pp-cat-scratch-mat/`

---

## Architecture

```
stp-aff-post/
├── CLAUDE.md              # Project instructions + hard boundaries
├── AGENTS.md              # Agent instructions (Codex/Claude)
├── pyproject.toml         # deps: streamlit, playwright
│
├── scripts/
│   ├── scrape.py          # Dataclasses: Product, Post, PostStats + save/load helpers
│   ├── scraper.py         # Playwright scraper (ใช้ไม่ได้กับ Shopee SSO → ดู "Scrape Method" ด้านล่าง)
│   ├── run_scrape.py      # CLI: --import JSON, --latest, --batches, --stats
│   ├── bookmarklet.js     # Chrome console bookmarklet สำหรับ manual scrape
│   ├── select.py          # Product scoring: WEIGHTS = {comm:0.35, sales:0.30, images:0.15, fresh:0.20}
│   ├── caption.py         # Caption generator: hook templates + banned phrases + CTA
│   ├── image.py           # DALL-E prompt builder + image file management
│   ├── package.py         # Create post package directory
│   └── db/
│       ├── models.py      # SQLite schema (batches, products, posts, post_stats)
│       ├── sqlite_repo.py # SQLiteProductRepository — CRUD ทั้งหมด
│       └── repository.py  # Abstract base (ไม่ได้ใช้งานจริง)
│
├── dashboard/             # Streamlit UI (scaffold แล้ว ยังไม่เสร็จ)
│   ├── app.py
│   └── pages/
│       ├── overview.py, products.py, posts.py
│       ├── performance.py, record_stats.py
│       ├── select_caption.py, image_gen.py
│
├── templates/
│   └── caption_fb.md      # Caption style guide
│
├── config/
│   └── settings.toml      # App config
│
└── output/
    ├── stp_aff.db                              # SQLite DB (batches, products, posts, stats)
    ├── research/                                # ข้อมูลสินค้าที่ค้นพบ เก็บไว้คัดเลือกภายหลัง
    │   ├── imports/                             # JSON ต้นทางจากการค้นหา
    │   ├── scrapes/                             # snapshot ข้อมูลสินค้า
    │   └── image-tests/<date>-<product>/        # ภาพทดลองก่อนเลือกทำโพสต์
    ├── ready-to-post/                           # package ที่พร้อมให้ตรวจและโพสต์ด้วยคน
    │   └── <date>-<product>/                    # โครงสร้าง package ตามรายการด้านล่าง
    └── published/                               # package ที่โพสต์แล้ว
        └── <date>-<product>/
            ├── post.json   # {product_name, caption, affiliate_link, images, status}
            ├── caption.txt
            ├── product.json
            ├── original/   # รูป reference จาก listing (ห้ามโพสต์)
            ├── generated/  # รูปที่ ChatGPT web หรือ Codex image_gen สร้างใหม่
            └── image-generation.md # prompt และ provenance ของรูป
```

### Image generation: Claude Code และ Codex

- **Claude Code:** ใช้ Chrome MCP เปิด ChatGPT web ที่ login แล้ว อัปโหลดรูป reference สร้างภาพ แล้วดาวน์โหลดจากบทสนทนา บันทึก URL ของบทสนทนาและ prompt ไว้ใน `image-generation.md`
- **Codex:** ใช้เครื่องมือ `image_gen` โดยแนบรูป reference ภาพจะไม่ปรากฏใน ChatGPT web history ให้ copy output เข้าโฟลเดอร์งานและบันทึก prompt, source image, เวลา และชื่อไฟล์ไว้ใน `image-generation.md`
- กติกาปัจจุบัน: ทุกโพสต์ใช้ภาพ UGC แยกเต็มเฟรม 4 รูป โดยรูปแรกเป็น Hero และต้องบันทึก prompt/ที่มา/ลำดับภาพใน `image-generation.md`
- ถ้าทำภาพ 4 ใบสำหรับโพสต์เดียว ให้เป็นไฟล์ภาพเดี่ยว 4 ไฟล์ที่คุมโทนเดียวกัน ไม่สร้างเป็น collage
- ทั้งสองทางต้องตรวจความตรงกับสินค้าและห้ามโพสต์อัตโนมัติ
- คู่มือและตัวอย่าง log อยู่ใน `templates/image_generation.md`

---

## วิธี Scrape ที่ใช้ได้จริง

### Method 1: AppleScript → Chrome JS injection (ใช้ได้ macOS เท่านั้น)

Shopee affiliate dashboard ต้อง login ด้วย session จริง — Playwright + stealth ถูก detect ทุกที

**วิธีที่ work:**
1. User login Shopee affiliate ใน Chrome ปกติก่อน
2. ใช้ AppleScript inject JavaScript เข้า Chrome tab ที่เปิดอยู่
3. JS extract product data → return JSON string

```bash
# ต้องเปิด: Chrome → View → Developer → Allow JavaScript from Apple Events
# หรือ toggle ผ่าน System Events:
osascript -e '
tell application "Google Chrome" to activate
delay 0.5
tell application "System Events"
    tell process "Google Chrome"
        click menu item "Allow JavaScript from Apple Events" of menu "Developer" of menu item "Developer" of menu "View" of menu bar 1
    end tell
end tell
'

# Execute JS ใน Chrome tab
osascript -e '
tell application "Google Chrome"
    tell active tab of front window
        execute javascript "... JS code ..."
    end tell
end tell
'
```

**ข้อจำกัด:**
- macOS only
- ต้องเปิด "Allow JavaScript from Apple Events" ใน Chrome (ปิดทุกครั้งที่ Chrome restart)
- ต้องมี Accessibility permission สำหรับ System Events keystroke

### Method 2: Bookmarklet (manual backup)

ถ้า AppleScript ไม่ work:
1. เปิด Chrome → login Shopee affiliate
2. F12 → Console → paste `scripts/bookmarklet.js` → Enter
3. JSON file download อัตโนมัติ
4. Import: `python scripts/run_scrape.py --import ~/Downloads/shopee-scrape-*.json`

---

## วิธี Generate Image

### ChatGPT Web → DALL-E (ใช้ได้จริง)

ไม่ใช้ OpenAI API key — ใช้ ChatGPT web ผ่าน browser automation

**Flow:**
1. เปิด ChatGPT ใน Chrome (regular chat, **ไม่ใช่ temporary chat** — temporary ไม่รองรับ image gen)
2. Paste prompt ด้วย ClipboardEvent (reliable กว่า System Events paste)
3. Submit ด้วย:
   - **JS click send button**: `document.querySelector('button[data-testid="send-button"]').click()` — ใช้ได้ถ้ามี Allow JS from Apple Events
   - **System Events keystroke**: `keystroke return` — ใช้ได้ถ้ามี Accessibility permission
4. Poll response: หา `[data-message-author-role=assistant]` หรือ body text ที่มี "ChatGPT พูดว่า"
5. Download รูป: หา `img[alt="รูปภาพที่สร้าง 1"]` → canvas → toBlob → download

**Code สำหรับ paste prompt (JS injection):**
```javascript
(function() {
    var editor = document.querySelector('#prompt-textarea') || document.querySelector('[contenteditable=true]');
    if (!editor) return 'NO_EDITOR';
    editor.focus();
    var dt = new DataTransfer();
    dt.setData('text/plain', `PROMPT_TEXT_HERE`);
    var evt = new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true});
    editor.dispatchEvent(evt);
    return 'PASTED';
})()
```

**Prompt template** (อยู่ใน `scripts/image.py` → `build_gen_prompt()`):
```
Generate a product photo of [product description].
[key features from product name].
Lifestyle product photography style, soft natural lighting.
No text, no logos, no watermarks.
```

---

## วิธี Get Affiliate Link

Shopee affiliate link ไม่ได้มาพร้อม scrape — ต้องสร้างใน Shopee Affiliate Dashboard พร้อม Sub ID ของโพสต์นั้น

**Flow (AppleScript):**
1. สร้าง Sub ID ในหน้าเลือกสินค้า (หรือใช้ `scripts.sub_id.generate_sub_id(item_id)`)
2. Navigate Chrome ไปที่ Shopee Affiliate > ลิงก์ที่กำหนดเอง
3. วาง URL สินค้า Shopee และ Sub ID → กด Get Link
4. Copy short link → วางในหน้าเลือกสินค้าและยืนยันว่า ID ถูกใส่ตอนสร้างลิงก์
5. Save post; ระบบเก็บ Sub ID ไว้ใน DB และ package

**ปัญหาที่เจอ:**
- หลัง scroll ลงไป กดปุ่มไม่ติด (button ถูก overlay)
- ต้อง scroll ให้ product อยู่ใน viewport ก่อนกด

---

## งานที่ต้องทำต่อ

### Priority 1: ตรวจ Post #6 และทำ Post #7 ให้จบ
- [x] Get affiliate link สำหรับ P&P แผ่นลับเล็บแมว (product-16, comm 42%)
- [ ] Get affiliate link สำหรับ โคมไฟข้างเตียง (product-7, comm 12%, sales 20K)
- [x] Generate image สำหรับ Post #6 (P&P แผ่นลับเล็บแมว)
- [ ] Generate image สำหรับ Post #7 (โคมไฟข้างเตียง)
- [ ] STP ตรวจและอนุมัติ Post #6
- [ ] Update post package สำหรับ Post #7

### Priority 2: Automate ให้เป็น single command
- [ ] สร้าง `scripts/run_flow.py` ที่รวม SCRAPE → SELECT → CAPTION → IMAGE → PACKAGE
- [ ] Handle Chrome automation (AppleScript) ใน Python wrapper
- [ ] Auto-retry affiliate link extraction (scroll + click)
- [ ] Support image generation through ChatGPT web (Claude) and `image_gen` (Codex), including output copy and provenance log

### Priority 3: Dashboard
- [ ] Streamlit dashboard (scaffold อยู่ใน `dashboard/`) ยังไม่ functional
- [ ] ดู plan อยู่ที่ `.claude/plans/twinkling-waddling-zebra.md`

### Priority 4: Improvements
- [ ] Support batch processing (หลายสินค้าต่อ run)
- [ ] Better caption generation (ตอนนี้ template-based, caption ที่ใช้จริงเขียนมือ)
- [ ] Image validation (ตรวจว่ารูป gen ตรงกับสินค้า)
- [ ] FB posting integration (manual → semi-auto)

---

## DB Schema

```sql
batches   (id, name, source, product_count, scraped_at)
products  (id, batch_id FK, item_id, name, shop_name, affiliate_link,
           image_urls JSON, commission_rate, sales_count, category,
           price_range, scraped_at)
posts     (id, product_id FK, platform, caption, affiliate_link,
           image_paths JSON, status, posted_at, fb_post_id, created_at)
post_stats (id, post_id FK, clicks, orders, commission, reach, engagement, recorded_at)
```

**Post status flow:** `draft → ready → posted → archived`

---

## Key Python Imports

```python
from scripts.scrape import Product, Post, PostStats
from scripts.db.sqlite_repo import SQLiteProductRepository
from scripts.select import rank_products, score_product
from scripts.caption import generate_caption, generate_caption_draft
from scripts.image import build_gen_prompt, save_generated_image
from scripts.package import create_package
```

---

## Hard Boundaries (จาก CLAUDE.md)

- ห้ามโพสต์เองโดยไม่ได้รับอนุมัติจาก STP
- ห้ามใส่ราคาในโพสต์
- ห้ามอ้าง claim ที่ไม่มีหลักฐาน
- ห้ามใช้รูปจาก listing โดยตรง — gen รูปใหม่เสมอ
- ห้ามใช้ OpenAI API key — ใช้ ChatGPT web ผ่าน browser เท่านั้น
- ห้ามใส่ secret ในโค้ดหรือ commit

---

## macOS Prerequisites

สำหรับ browser automation ต้องมี:
1. **Chrome** — View → Developer → Allow JavaScript from Apple Events (ต้องเปิดใหม่ทุกครั้งที่ Chrome restart)
2. **Accessibility permission** — System Settings → Privacy & Security → Accessibility → enable Claude (หรือ app ที่รัน)
3. **Shopee login** — เปิด Chrome แล้ว login affiliate.shopee.co.th ก่อน
4. **ChatGPT login** — เปิด chatgpt.com แล้ว login ก่อน
