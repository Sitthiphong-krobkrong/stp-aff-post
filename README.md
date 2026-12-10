# stp-aff-post

ระบบเตรียม Facebook post สำหรับ **STP Picks** affiliate — scrape Shopee → gen รูป UGC → เขียน caption → QA → ready-to-post

> กฎการทำงานและ workflow รายละเอียดอยู่ใน `RULES.md` (shared), `CLAUDE.md` (Claude), `AGENTS.md` (Codex)

---

## Flow

```
① SCRAPE    scraper.py + Playwright headless — ดึง product / link / image จาก Shopee Affiliate
    ↓
② SELECT    mass market gate → commission gate (≥฿10) → image_gen risk → dedup → rank
    ↓           download ref image → resize 512×512 → gen Sub ID → verify link redirect
③ CAPTION   Claude อ่าน ref image + SKILL.md → เขียน caption.txt (Thai casual)
    ↓
④ BRIEF     Claude เขียน image-generation.md (4 shot descriptions + camera distance)
    ↓
⑤ IMAGE     Codex image_gen — 01-hero (1 call) → 02/03/04 parallel (3 calls), ทั้งหมดใช้ ref-512
    ↓           combined_preview.py → combined-preview.png (QA เท่านั้น)
⑥ QA        pipeline.py qa --check-only (structural, 0 AI token) → ถ้าผ่าน → AI visual QA
    ↓
⑦ OVERLAY   เขียน image_callouts ใน post.json → overlay.py → annotated/ → อัปเดต image_paths
    ↓
⑧ READY     output/ready-to-post/YYYY-MM-dd_HHmm-<product>/
    ↓
⑨ SCHEDULE  STP ตั้งเวลา 12:00 / 21:00 ใน Facebook → agent ย้าย → scheduled/
    ↓
⑩ PUBLISH   หลัง post จริง → ย้าย scheduled/ → published/ → อัปเดต published_index.json
```

**ใครทำอะไร:**

| Step | Claude | Codex | STP |
|---|---|---|---|
| ① Scrape | Chrome MCP headless | ✓ | — |
| ② Select | ✓ | ✓ | — |
| ③ Caption | ✓ | ✓ | — |
| ④ Brief | **เขียน brief** | — | — |
| ⑤ Gen | — | **รัน image_gen** | — |
| ⑥–⑦ QA + Overlay | ✓ | ✓ | — |
| ⑨ Schedule | — | — | **ตั้งเวลา Facebook** |
| ⑩ Publish | ย้าย folder | ย้าย folder | **กดโพสต์จริง** |

---

## Daily Cadence

| รอบ | เวลา (ICT) |
|-----|-----------|
| กลางวัน | 12:00 |
| เย็น | 21:00 |

2 package ต่อวัน ไม่ซ้ำ item_id และ product_type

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
