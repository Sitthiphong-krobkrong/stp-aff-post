# stp-aff-post

ระบบเตรียม Facebook post สำหรับ **STP Picks** affiliate — scrape Shopee → gen รูป UGC → เขียน caption → QA → ready-to-post

> กฎการทำงานและ workflow รายละเอียดอยู่ใน `CLAUDE.md` (Claude) และ `AGENTS.md` (Codex)

---

## Flow

```
SCRAPE     ดึงสินค้า + รูป + link จาก Shopee Affiliate (background)
   ↓
SELECT     ตรวจ dedup, commission gate ≥ ฿20, image_gen risk screen
   ↓
LINK       สร้าง Affiliate link + Sub ID ทันที (ก่อน caption)
   ↓
CAPTION    ดู ref image จริงก่อน → เขียน caption Thai casual pain-solution
   ↓
IMAGE      Codex image_gen — 4 UGC รูป (hero → 02/03/04 parallel)
   ↓
QA         pipeline.py qa --check-only (0 AI token) → overlay → annotated/
   ↓
READY      output/ready-to-post/YYYY-MM-dd_HHmm-<product>/
   ↓
SCHEDULE   STP ตั้งเวลา 07:00 / 12:00 / 18:00 ใน Facebook
```

---

## Daily Cadence

| รอบ | เวลา (ICT) |
|-----|-----------|
| เช้า | 07:00 |
| กลางวัน | 12:00 |
| เย็น | 18:00 |

3 package ต่อวัน ไม่ซ้ำ item_id และ product_type

---

## Scripts

| Script | ใช้ทำอะไร |
|--------|-----------|
| `pipeline.py prepare --date YYYY-MM-DD` | เลือกสินค้า + caption + download ref + verify link |
| `pipeline.py assemble --handoff <file>` | สร้าง package หลัง Codex gen เสร็จ |
| `pipeline.py qa --source <dir> --check-only` | Structural QA (0 AI token) |
| `pipeline.py status` | ดูสถานะ queue ทั้งหมด |
| `verify_link.py --package <dir> --update` | ตรวจ affiliate link destination + บันทึกใน product.json |
| `overlay.py --package <dir>` | วาง text callout บน 4 รูป → annotated/ |
| `combined_preview.py` | สร้าง 2×2 grid สำหรับ QA (ไม่โพสต์) |
| `import_performance.py --csv <file>` | Import Shopee Affiliate report → data/performance.json |
| `run_scrape.py` | Scrape สินค้าจาก Shopee Affiliate session |

---

## File Structure

```
output/
  research/
    01-scrapes/          ข้อมูลดิบจาก scrape
    02-candidates/       สินค้าที่กำลังพิจารณา (จัดตามวันโพสต์)
    03-qa-pending/       package รอ QA ภาพ
    00-archive/          candidate/package ที่ใช้ต่อไม่ได้ + เหตุผล
  ready-to-post/         package ผ่าน QA พร้อมให้ STP ตั้งเวลา
  published/             package ที่โพสต์แล้ว
  published_index.json   dedup index (item_id + product_type)

config/
  image_gen_risk.json    keyword list RED/YELLOW สำหรับ image_gen screening

data/
  performance.json       click/order data จาก Shopee Affiliate report

<package>/
  product.json           ข้อมูลสินค้า + affiliate link + QA checks
  caption.txt            caption สำหรับ FB post
  post.json              package schema (image_paths, callouts, caption)
  original/              รูปจาก listing (reference เท่านั้น)
  generated/             รูปที่ Codex สร้าง (clean)
  annotated/             รูปที่ผ่าน overlay (มี callout) — upload Facebook
  image-generation.md    prompt + provenance
```

---

## Package Schema (post.json)

| Field | ค่า |
|-------|-----|
| `package_type` | `"production_qa_pending"` |
| `publish_allowed` | `false` (บังคับ) |
| `image_paths` | `["annotated/01-hero.png", "annotated/02-close-up.png", "annotated/03-wide-angle.png", "annotated/04-context.png"]` |
| `image_callouts` | callout 1 ตัวต่อรูป, 3-6 คำ, x/y ∈ [0,1] |
| `caption` | ตรงกับ caption.txt ทุกตัวอักษร |

## QA Gates

Structural QA ตรวจอัตโนมัติ (ไม่ใช้ AI):
- affiliate link format + destination check (`matched=true`)
- caption ตรงกับ post.json, CTA บรรทัดสุดท้าย, hashtag 3 แท็กพอดี
- image set ครบ 4 ไฟล์, ไม่ซ้ำ (SHA-256 + dHash)
- listing_reference_img_path + ref-512.webp มีอยู่จริง
- publish_allowed=false ทุก package

---

## Requirements

- Python 3.15+, Pillow, Playwright
- Claude Code CLI + Chrome MCP extension (Claude workflow)
- Codex with `image_gen` enabled (Codex workflow)
- Chrome: Shopee Affiliate session (background/headless)
