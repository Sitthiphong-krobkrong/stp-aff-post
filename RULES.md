# STP Picks — Shared Rules (single source of truth)

> อ่านไฟล์นี้ก่อนเสมอ — ทั้ง Claude และ Codex ใช้ rules ชุดเดียวกัน
> อัปเดตที่นี่ที่เดียว ไม่ต้องแก้ทั้ง CLAUDE.md และ AGENTS.md แยกกัน

---

## Mission

Agent ทำงานตั้งแต่เลือกสินค้า ตรวจข้อมูล สร้างรูป/caption จนส่ง package ที่ผ่าน QA; STP ทำทั้งการตั้งเวลาและตรวจ scheduled posts ใน Facebook ก่อนเผยแพร่

---

## Flow (9 ขั้น)

```
1. SCRAPE   — ใช้ Shopee Affiliate session แบบเบื้องหลัง ดึงสินค้า+รูป+link
              affiliate link อ่านจาก textarea ใน modal (ไม่ใช่ input)
              image URL: walk UP 3 ระดับจาก button → img[src*="susercontent"] ตัวแรก
              follow redirect ด้วย Python เพื่อ item_id

2. SELECT   — กรอง mass market ก่อน: ยอดขาย ≥ 1,000, ราคา ฿100–400,
              everyday category — ไม่ผ่านให้ข้ามทันที
              run check-candidate ก่อนสร้าง candidate folder
              ตรวจ published_index.json สำหรับ item_id + product_type ซ้ำ
              ค่าคอมต่อออเดอร์ตาม commission gate ด้านล่าง; ประเมิน image_gen_risk ก่อน confirm

3. LINK     — สร้าง Affiliate link + Sub ID ทันทีหลัง product confirmed
              ก่อน caption และ image gen เสมอ
              **Sub ID format** (ขั้นกว่า, 4 fields):

              | Field   | ค่า                          | ตัวอย่าง            |
              |---------|------------------------------|---------------------|
              | Sub_id 1 | `STPPicks`                  | `STPPicks`          |
              | Sub_id 2 | PascalCase ของ product_type  | `VegetableSlicer`   |
              | Sub_id 3 | item_id (ตัวเลข)             | `26235515484`       |
              | Sub_id 4 | `FB` + วันโพสต์ YYYYMMDD    | `FB20261213`        |

              Report แสดง: `STPPicks-VegetableSlicer-26235515484-FB20261213---`
              Script: `scripts/batch_link.py` / `scripts/sub_id.py`

4. CAPTION  — ดาวน์โหลด + เปิดดู ref image จริงก่อนเสมอ จึงค่อยเขียน caption

5. IMAGE    — Claude เขียน image-generation.md (brief) ก่อนเสมอ
              Codex รับ brief แล้วรัน image_gen
              ถ้าไม่มี brief ให้หยุดและแจ้ง STP

6. QA       — python scripts/pipeline.py qa --source <dir> --check-only (0 AI tokens)
              ผ่านค่อยทำ AI visual QA โดยอ่าน combined-preview.png ก่อน 1 call
              เปิดรูปรายตัวเฉพาะเมื่อพบ issue ใน combined-preview

7. PACKAGE  — รวมรูปใหม่ + caption + affiliate link; ตรวจ item/sub ID ซ้ำ

8. SCHEDULE — STP ตั้งเวลาที่ 12:00, 21:00 ผ่าน Facebook แล้วแจ้ง Agent
              Agent ย้าย package จาก ready-to-post/ → scheduled/ ทันที
              `python3 scripts/pipeline.py mark-scheduled --date YYYY-MM-DD`

9. REVIEW   — STP ตรวจโพสต์ใน Facebook; แก้/ยกเลิกก่อนเวลาเผยแพร่หากพบปัญหา
              หลังเวลาโพสต์ launchd รัน `pipeline.py mark-published` (12:15, 21:15)
              ย้าย scheduled/ → published/ + อัปเดต published_index.json อัตโนมัติ
              ถ้า STP ยกเลิกโพสต์ ให้ย้าย package ออกจาก scheduled/ ก่อนถึงเวลานั้น
```

---

## Daily posting cadence

- เตรียม 2 สินค้าไม่ซ้ำกันต่อวัน สำหรับรอบ 12:00 และ 21:00 (Asia/Bangkok)
- กำหนดหนึ่งสินค้าต่อหนึ่งรอบ และเขียนรอบเป้าหมายไว้ใน package
- ตรวจ listing, affiliate link และ commission จากแหล่งข้อมูลจริงก่อนเลือก

---

## Hard boundaries

- STP ตั้งเวลาโพสต์ล่วงหน้าผ่าน Facebook หลัง package ผ่าน QA; ห้ามเผยแพร่ทันที
- ต้องเหลือเวลาพอให้ STP ตรวจ แก้ หรือยกเลิก scheduled post ก่อนถึงเวลา
- ห้าม invent ราคา, ค่าคอม, รีวิว, คุณสมบัติที่ไม่มีในข้อมูลต้นทาง
- ห้ามใช้รูปจาก listing โดยตรง — ต้อง gen รูปใหม่เสมอ
- ห้ามใส่ secret / password ในโค้ดหรือ commit
- **ห้ามเปิดหน้าเว็บให้เห็นบนจอหรือสลับหน้าต่าง/แท็บ Chrome ของ STP**
  ใช้ CLI, API หรือ browser headless/background เท่านั้น
  ถ้า session Affiliate ทำเบื้องหลังไม่ได้ ให้บันทึก blocked/QA pending

---

## Product selection rules

- **Mass market gate (ทำก่อน):** ยอดขาย ≥ 1,000 orders, ราคา ฿100–400,
  everyday category (kitchen/home/phone accessories/cleaning)
  ไม่ผ่านให้ข้ามทันที; เลี่ยง niche/professional; skip food ถ้า STP ไม่ขอ

- **Image gen risk screen (ทำก่อน confirm):** ประเมินว่า image_gen reproduce ได้แม่นยำหรือไม่
  `image_gen_risk_high`: ปลั๊กไฟ/เต้ารับ, สายชาร์จที่ต้องแสดง port configuration,
  อุปกรณ์ไฟฟ้าที่มี port/connector หลายแบบ — flag ให้ STP หรือเลือก product อื่น
  ถ้าเริ่ม package แล้ว image_gen ทำออกมาไม่ถูก → archive ทันที หา replacement แทน

- **run `check-candidate` ก่อนสร้าง candidate folder ทุกครั้ง (บังคับ):**
  `python3 scripts/pipeline.py check-candidate --item-id <id> --product-type <type>`
  ถ้าผลแสดง CONFLICT → archive + หาสินค้าอื่น; ห้ามสร้างไฟล์ใน `research/02-candidates/`

- ก่อนสร้าง `research/02-candidates/` folder ต้องดาวน์โหลดภาพจาก listing เดียวกัน
  เข้า `original/` อย่างน้อย 1 ไฟล์ และบันทึก path + URL ใน `product.json`

- ตรวจ `output/published_index.json` (อ่านไฟล์เดียว) สำหรับ item_id และ product_type ซ้ำ
  อัปเดต published_index.json ทุกครั้งที่ package ย้ายไป `output/published/`

- ยืนยัน Affiliate offer กับ listing มี item ID เดียวกัน ก่อนเลือก

- ใช้ `scripts/select.py` scores เรียงลำดับ candidate เท่านั้น
  คะแนนสูงไม่แทนที่ offer verification, affiliate link/Sub ID, ภาพอ้างอิง

- เปรียบ: ราคา offer, ยอดขาย, อัตราค่าคอมช่องทาง social, ค่าคอมต่อออเดอร์
  `% ลด` = ส่วนลดสินค้า ไม่ใช่ค่าคอม ใช้ `อัตราค่าคอมมิชชัน` เท่านั้น

- **Selection gates (single source of truth — โค้ดอยู่ที่ `scripts/product_select.py`):**

  | Mode | ราคา | ยอดขาย | Rating | ค่าคอม/ออเดอร์ |
  |---|---|---|---|---|
  | `normal` | ฿100–400 (mass market) | ≥ 1,000 | — | ≥ ฿10 |
  | `first_sale` (ช่วงหา order แรก) | ฿49–299 | ≥ 1,000 | ≥ 4.7 | ≥ ฿5 |

  ค่าคอม = ราคาต่ำสุด × social rate; archive ด้วยเหตุผล `commission_below_threshold`
  STP override ได้ด้วยตนเอง; ถ้าเปลี่ยนค่า ให้แก้ตารางนี้ + โค้ดพร้อมกัน

- **Agent ต้องตรวจ affiliate link destination ก่อน ready-to-post ทุกครั้ง**
  เปิด short link ตรวจ redirect ไปถึง item ID ที่ถูก แล้วบันทึกใน `product.json`
  ใช้ `scripts/verify_link.py` เท่านั้น: ไล่ redirect ทีละ hop หยุดทันทีที่เห็น item_id (ไม่โหลดหน้าสินค้า)
  และ link ที่ผ่านแล้วถูก cache ใน `output/link_verify_cache.json` — ทุกการตรวจ = 1 click ใน report
  **ห้ามเปิด/คลิก affiliate link เองใน browser หรือจากโพสต์ Facebook เพื่อทดสอบ** (ทำให้ click data ปนเปื้อน)

---

## Performance tracking

- Export จาก Affiliate Portal ทั้ง **Click report** และ **Conversion report** (click report ไม่มี order)
  วางใน `click-reports/` แล้วรัน
  `python3 scripts/import_performance.py --rebuild --csv click-reports/<click>.csv click-reports/<conversion>.csv`
- import ซ้ำได้ (จำ click id / order id); แยก `clicks_facebook` กับ `clicks_other` (Others มักเป็น self-click)
- Sub ID ใหม่ต้องเป็น 4 field เสมอ (`scripts/batch_link.py`); ห้ามพิมพ์ Sub ID เองแบบติดกัน
- ถ้าคอลัมน์ Conversion report ไม่ตรง ให้รัน `--show-columns` แล้วเพิ่มชื่อ column ในสคริปต์
- วาง CSV ใน `click-reports/` แล้ว launchd รัน `pipeline.py import-reports` ให้เอง (import เฉพาะไฟล์ใหม่/เปลี่ยน)

---

## Lifecycle automation (launchd, 0 AI tokens)

| Job | เวลา | คำสั่ง |
|---|---|---|
| `com.stp.picks.check-ready` | 08:00 | `pipeline.py check-ready --days 2 --notify` แจ้งเตือนถ้ารอบไหนยังไม่มี package |
| `com.stp.picks.mark-published` | 12:15, 21:15 | `pipeline.py mark-published --notify` |
| `com.stp.picks.import-reports` | ไฟล์ใหม่ใน `click-reports/` | `pipeline.py import-reports --notify` |

- plist ต้นฉบับอยู่ที่ `ops/launchd/`; ติดตั้ง `scripts/install_launchd.sh` / ถอน `scripts/uninstall_launchd.sh`
- log: `output/logs/<label>.log`
- Agent ไม่ต้องย้าย scheduled → published หรือถามสถานะความพร้อมเอง ให้ดูผลจากคำสั่งด้านบน

---

## Package schema (ต้องมีตั้งแต่สร้าง post.json)

| Field | ค่า | หมายเหตุ |
|---|---|---|
| `package_type` | `"production_qa_pending"` | สำหรับ package สินค้าจริงระหว่าง QA |
| `publish_allowed` | `false` | บังคับ; STP ควบคุมผ่าน Facebook |
| `caption` | ข้อความเดียวกับ `caption.txt` | เขียนพร้อมกันจากแหล่งเดียว |
| `product_name` | ต้องตรงกับ `product.json` | copy ตรงๆ ไม่ตัดหรือเพิ่ม |
| `image_paths` | `["annotated/01-hero.png", ...]` | canonical names เสมอ |
| `image_callouts` | keys: `01-hero.png`, `02-close-up.png`, `03-wide-angle.png`, `04-context.png` | ตรงกับ image_paths |
| `listing_reference_img_path` | `"original/ref-512.webp"` | required; .webp เสมอ |
| `listing_reference_img_url` | URL จาก susercontent | required; บันทึกพร้อมดาวน์โหลด |

---

## Caption rules

- ดาวน์โหลด + เปิดดู ref image จริงก่อนเสมอ — ห้ามอิงจากชื่อหรือ search result
- อ่าน `.claude/skills/stp-affiliate-caption/SKILL.md` ทุกครั้งก่อนเขียน
- Angle: Problem–Solution / Lifestyle / Feature–Benefit / Convenience ตาม skill
- CTA บรรทัดสุดท้าย: `พิกัดสินค้า: <URL>` — ห้ามใช้รูปแบบอื่น
- Hashtag 3–6 รายการ รวม `#STPPicks` และ `#ShopeeAffiliate`; วางก่อนบรรทัดพิกัด
- Quality gate: score ≥ 8.0 ถึงจะ READY; ต่ำกว่า 8.0 ต้องแก้ก่อน save
- **ห้ามมี style label** ใน `caption.txt` หรือ `post.json` — save final clean text เท่านั้น

---

## Image generation rules

**สไตล์: Authentic Commercial UGC** — ภาพมือถือธรรมชาติ สินค้าเด่น ฉากบ้านสะอาด
ไม่จงใจทำภาพสั่น เบลอ รก หรือสกปรก ไม่ใช้ studio/โฆษณาที่จัดเกินจริง

**ลำดับ image_gen:** สร้าง 01-hero ก่อน 1 call → ส่ง 02/03/04 parallel ใน 1 ชุด
ทั้งสี่ call ใช้ ref-512 เป็น reference; ไม่ส่ง hero เป็น reference สำหรับ 02-04

**resize ก่อนส่งเสมอ:** `sips --resampleHeightWidth 512 512 input.webp --out ref-512.webp`
ลด input token ~73% โดยไม่กระทบ shape/color/material

**Shot brief standard:**
- `02-close-up` ต้องมี: `camera SUBSTANTIALLY closer than 01-hero`
- `03-wide-angle` ต้องมี: `camera NOTICEABLY farther back than 01-hero`
- shots ที่เสี่ยงสับสนต้องมี explicit negatives

**บทบาทแต่ละ shot (บังคับทุก product):**

| Shot | ตอบคำถาม | หลักสำคัญ |
|---|---|---|
| `01-hero` | น่าซื้อไหม — ได้อะไร | medium shot สินค้าเต็มตัว พร้อมใช้งาน ไม่ empty showroom |
| `02-close-up` | ทำมาดีไหม | กล้องใกล้กว่า hero อย่างชัดเจน โฟกัสวัสดุ/โลโก้/กลไก |
| `03-wide-angle` | ใหญ่แค่ไหน | กล้องไกลกว่า hero เห็นฉากรอบข้างเพื่อประเมิน scale |
| `04-context` | ใช้ยังไงในชีวิตจริง | hand/arm only (default); ห้ามโชว์ใบหน้า; ต้องมี action จริง |

**01-hero ห้าม showroom:** สินค้าที่มีพื้นที่เก็บของต้องแสดง after state
(ของวางหลวมๆ 2–4 ชิ้นตาม use case จริง ไม่ใช่พื้นที่ว่างเปล่า)

**UGC prompt template (บังคับทุก call — 3 ส่วน):**
1. **Scene authenticity** — ฉากบ้านจริง สะอาด น่าเชื่อ ของประกอบ casual 1–2 ชิ้น
2. **Camera/physical** — `natural smartphone photo, clear product, believable scale and perspective, realistic contact and light, product resting firmly on surface with soft shadow underneath, one-directional natural light from window or single ambient source creating realistic uneven shadows`
3. **Negative block** — `NOT studio lighting, NOT advertising style, NOT artificial clutter, NOT dirt, NOT deliberate blur or camera shake, NOT invented product details, NOT fake logos or promotional text, NOT floating, NOT hovering above surface, NOT unrealistic scale, NOT showroom, NOT interior design magazine photo, NOT CGI, NOT 3D render, NOT perfectly even lighting, NOT symmetrical composition`

**ฉากสินค้าไฟฟ้า (มีสายปลั๊ก):** แสดงสายไฟทุก shot
`power cord visible exiting from [base/back], running naturally along [floor/counter] and off-frame toward an outlet`

**ฉากสินค้าทำความสะอาด:** ห้องน้ำได้รับการดูแล กระเบื้อง/ยาแนวสะอาด พื้นแห้ง
ห้ามมีคราบรา คราบหนัก ขยะ; ให้ตัวสินค้าเด่น ไม่สื่อประสิทธิภาพเกินหลักฐาน

**REGEN:** ย้ายไฟล์เดิมเข้า `generated/archive/` เพิ่ม suffix `_v1`, `_v2` ก่อน overwrite
`generated/` มีแค่ 4 ไฟล์ canonical เสมอ

**หลัง gen เสร็จ:**
- สร้าง `combined-preview.png` (2×2 ตาราง ไม่มีข้อความ) ด้วย `scripts/combined_preview.py`
- **ห้ามสร้าง `combined-preview-with-callouts.png`** เด็ดขาด
- หลัง QA ผ่าน: เขียน `image_callouts` ใน `post.json` → รัน `scripts/overlay.py --package <dir>`
  → อัปเดต `image_paths` ให้ชี้ไปที่ `annotated/`
- callout: 1 ตัวต่อรูป, 2–6 กลุ่มคำ, ภาษาไทย casual, ตำแหน่ง `x`/`y` ใน [0,1]
- font: Sriracha-Regular; style: pill ขาวกึ่งโปร่งใส มุมมน text สีเข้ม

**ชื่อไฟล์ canonical:** `01-hero.png`, `02-close-up.png`, `03-wide-angle.png`, `04-context.png`

**ห้ามใช้รูป original โดยตรง** (ลิขสิทธิ์ร้านค้า)
**ใช้ reference เพื่อรูปร่าง/สี/วัสดุเท่านั้น** — ห้ามคัดลอกฉากหรือ composition จาก reference

---

## File structure

```
output/
├── published_index.json          ← dedup index (อัปเดตทุก publish)
├── research/
│   ├── 00-archive/               ← candidate ซ้ำ/ใช้ไม่ได้/archive แล้ว
│   ├── 01-scrapes/               ← raw scrape data
│   ├── 02-candidates/
│   │   └── YYYY-MM-dd/           ← วันโพสต์เป้าหมาย (Asia/Bangkok)
│   │       └── <item-id>-<product>/
│   ├── 03-qa-pending/            ← รอ QA ภาพ/variant; ยังไม่ส่ง STP
│   ├── image-tests/              ← งานทดลองภาพ
│   └── spare/                    ← niche/ราคาเกิน เก็บไว้ถ้ามีโอกาส
├── ready-to-post/
│   ├── pending-slot/<item-id>-<product>/  ← ผ่าน QA แต่รอรอบ
│   └── YYYY-MM-dd_HHmm-<product>/        ← กำหนดรอบแล้ว รอ STP ตั้งเวลา
├── scheduled/                    ← STP ตั้งเวลาแล้ว รอโพสต์จริง
└── published/
    └── <date>-<product>/
        ├── product.json
        ├── original/             ← ref images (ห้ามโพสต์)
        ├── generated/            ← clean images (ไม่มี text)
        ├── annotated/            ← images + text callout (ใช้โพสต์ Facebook)
        ├── image-generation.md
        ├── caption.txt
        └── post.json
```

---

## Video production rules

- **Manual workflow เท่านั้น** — ไม่ต้อง automate; ดูรายละเอียดใน `videos/README.md`
- **Input**: 4 ภาพจาก `annotated/` ตามลำดับ อัปโหลดเข้า Google Flow ด้วยตนเอง
- **Prompt**: ใช้ Universal Master Prompt จาก `videos/UNIVERSAL_VIDEO_PROMPT.md` ทั้งชุด ห้ามแก้
- **Settings**: Aspect Ratio 9:16, single generation, output 1, 10–15s เท่านั้น
- **Publishing**: 21:00 Photo Post, 22:00 Facebook Reels (ยังทดลองอยู่)
- **Credits**: ~12–24 credits/generation; ตรวจก่อน generate; ห้าม regen โดยไม่จำเป็น
- ห้าม implement video automation เว้นแต่ STP สั่งชัดเจน
- **Video candidate — 1 ตัวต่อวัน:** ประเมิน VSS จาก `videos/PRODUCT_SELECTION.md`
  เลือก 1 ตัวที่ Tier สูงสุด; บันทึก `video_suitability_tier` และ `video_recommended: true`
  วาง `video-candidate.md` ใน folder ของสินค้าที่เลือก
  ถ้า Tier ต่ำกว่า B (< 60) ทั้งวัน ให้แจ้ง STP ก่อน
