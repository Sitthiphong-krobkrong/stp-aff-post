# Scrape / Select / Link

## Scrape

- **ทางหลัก (one paste):** `python3 scripts/offer_snippet.py --link-date <วันโพสต์ candidate> --force <item:shop:type:date ของ pack ที่เลือกแล้ว> | pbcopy`
  → STP paste ใน Console ของ affiliate.shopee.co.th (~40 วิ) → `offer-scrape-<date>.json` มี products (รวม rating)
  + backfill rating สินค้าเก่า + Sub ID link ของตัวที่ผ่าน gate เบื้องต้น
  → `run_scrape.py --import <file>` แล้ว `browser_link.py --apply <file> --package <dir>`
- วาง snippet ครั้งเดียวต่อ batch: ใส่ตัวหลัก + ตัวสำรอง 2 ตัวใน `--force` รอบแรก ให้ได้สต็อก ราคา ลิงก์ พร้อมกัน
  (ลิงก์ -V สร้างเฉพาะ pack ที่ `video_recommended`/`reel_planned` snippet ยังไม่ทำให้ตัวสำรองเอง)
- ค้นด้วยคำสั้น (ชื่อไทยยาวค้นไม่เจอ); เช็คสต็อกและรูปหน้าร้านก่อนเขียนการ์ดเรื่อง
- ห้ามยิง GraphQL ด้วย cookie/headless (โดน anti-bot); prepare ข้ามขั้นนี้เป็น default (`STP_COOKIE_LINK=1` เพื่อลองทางเดิม)
- ข้าม commission gate รายตัวได้เมื่อ STP สั่งเท่านั้น: `config/gate_override.json` (ใส่วันที่ + เหตุผล)
- ทางเดิม: ใช้ Shopee Affiliate session แบบเบื้องหลัง ดึงสินค้า+รูป+link
- affiliate link อ่านจาก textarea ใน modal (ไม่ใช่ input)
- image URL: walk UP 3 ระดับจาก button → `img[src*="susercontent"]` ตัวแรก
- follow redirect ด้วย Python เพื่อ item_id

## Selection

- **ใช้ `pipeline.py prepare` / `shortlist` เท่านั้น** — gate, dedup, ranking อยู่ในโค้ดแล้ว ไม่ต้องคิดซ้ำ
- **Mass market gate:** ยอดขาย, ราคา, everyday category (kitchen/home/phone accessories/cleaning)
  ไม่ผ่านให้ข้ามทันที; เลี่ยง niche/professional; skip food ถ้า STP ไม่ขอ
- **Selection gates (โค้ดอยู่ที่ `scripts/product_select.py`):**

  | Mode | ราคา | ยอดขาย | Rating | ค่าคอม/ออเดอร์ |
  |---|---|---|---|---|
  | `normal` | ฿100–400 (mass market) | ≥ 1,000 | — | ≥ ฿10 |
  | `first_sale` (ช่วงหา order แรก) | ฿100–400 | ≥ 5,000 | ≥ 4.8 (ไม่มี rating = ไม่ผ่าน) | ≥ ฿5 |

  ค่าคอม = ราคาต่ำสุด × social rate; archive ด้วยเหตุผล `commission_below_threshold`
  STP override ได้ด้วยตนเอง; ถ้าเปลี่ยนค่า ให้แก้ตารางนี้ + โค้ดพร้อมกัน
- `% ลด` = ส่วนลดสินค้า ไม่ใช่ค่าคอม ใช้ `อัตราค่าคอมมิชชัน` เท่านั้น
- คะแนนจาก `scripts/product_select.py` ใช้เรียงลำดับเท่านั้น ไม่แทน offer verification, link, ภาพอ้างอิง

- **Image gen risk screen (ก่อน confirm):** `image_gen_risk_high` = ปลั๊กไฟ/เต้ารับ, สายชาร์จที่ต้องแสดง port,
  อุปกรณ์ไฟฟ้าที่มี port/connector หลายแบบ — flag ให้ STP หรือเลือก product อื่น
  ถ้าเริ่ม package แล้ว image_gen ทำออกมาไม่ถูก → archive ทันที หา replacement แทน

- **Dedup:** `python3 scripts/pipeline.py check-candidate --item-id <id> --product-type <type>` ก่อนสร้าง candidate folder
  ถ้า CONFLICT → archive + หาสินค้าอื่น; dedup อ่านจาก `output/published_index.json` (item_id + product_type family)

- ยืนยัน Affiliate offer กับ listing มี item ID เดียวกัน ก่อนเลือก
- ref image ต้องมาจาก listing เดียวกัน; prepare บันทึก `listing_reference_img_path` + `listing_reference_img_url` ให้

## Link + Sub ID

- link พร้อม Sub ID มาจาก offer_snippet (ดู Scrape) — queue ที่แจ้ง `sub_id_link` pending = รอ apply ไฟล์ scrape
- **Sub ID format** (ขั้นกว่า, 4 fields — โค้ด `scripts/sub_id.py`):

  | Field | ค่า | ตัวอย่าง |
  |---|---|---|
  | Sub_id 1 | `STPPicks` | `STPPicks` |
  | Sub_id 2 | PascalCase ของ product_type | `VegetableSlicer` |
  | Sub_id 3 | item_id (ตัวเลข) | `26235515484` |
  | Sub_id 4 | `FB` + วันโพสต์ YYYYMMDD | `FB20261213` |

  Report แสดง: `STPPicks-VegetableSlicer-26235515484-FB20261213---`; ห้ามพิมพ์ Sub ID เองแบบติดกัน

- **ตรวจ link destination ก่อน ready-to-post ทุกครั้ง** ด้วย `scripts/verify_link.py` เท่านั้น
  (prepare ทำให้แล้ว): ไล่ redirect หยุดเมื่อเห็น item_id ไม่โหลดหน้าสินค้า; cache ใน `output/link_verify_cache.json`
  ทุกการตรวจ = 1 click ใน report
  **ห้ามเปิด/คลิก affiliate link เองใน browser หรือจากโพสต์ Facebook** (ทำให้ click data ปนเปื้อน)
