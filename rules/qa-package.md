# QA / Overlay / Package

## QA

- `python3 scripts/pipeline.py qa --source <dir> --check-only` (0 AI tokens) — ถ้า `ok=false` แก้ตาม `failed_checks` ก่อน
- ผ่านแล้วค่อยทำ AI visual QA: อ่าน `combined-preview.png` (สร้างด้วย `scripts/combined_preview.py`) 1 call
  เปิดรูปรายตัวเฉพาะเมื่อพบ issue ใน combined-preview
- **ห้ามสร้าง `combined-preview-with-callouts.png`** เด็ดขาด
- test assembly: ใช้ `--output output/research/image-tests/<test-name>` เท่านั้น

## Overlay

- หลัง QA ผ่าน: เขียน `image_callouts` ใน `post.json` → `scripts/overlay.py --package <dir>`
  → `image_paths` ชี้ไปที่ `annotated/` (upload annotated/ ขึ้น Facebook)
- callout: 1 ตัวต่อรูป, 2–6 กลุ่มคำ, ภาษาไทย casual, ตำแหน่ง `x`/`y` ใน [0,1]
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
