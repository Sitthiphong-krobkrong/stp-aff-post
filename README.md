# stp-aff-post

ระบบเตรียม Facebook post สำหรับ **STP Picks** affiliate — scrape Shopee → gen รูป UGC → เขียน caption → QA → ready-to-post

> กฎการทำงานอยู่ใน `RULES.md` (index) → `rules/*.md` แยกตาม stage (shared), `CLAUDE.md` (Claude), `AGENTS.md` (Codex)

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
⑤ IMAGE     Codex image_gen (ฉากมาจากคลังห้อง 5 ห้อง assets/rooms/ ที่ STP approve แล้ว ดู rules/image.md)
            Codex image_gen — 01-hero (1 call) → 02/03/04 parallel (3 calls), ทั้งหมดใช้ ref-512
    ↓           combined_preview.py → combined-preview.png (QA เท่านั้น)
⑥ QA        pipeline.py qa --check-only (structural, 0 AI token) → ถ้าผ่าน → AI visual QA
    ↓
⑦ OVERLAY   เขียน image_callouts ใน post.json → overlay.py → annotated/ → อัปเดต image_paths
    ↓
⑧ READY     output/ready-to-post/YYYY-MM-dd_HHmm-<product>/
    ↓
⑨ SCHEDULE  agent รัน fb_post.py photos --live (ตั้งเวลา 12:00 / 21:00 ผ่าน Graph API + ป้าย AI, หลังได้ OK จาก STP) → mark-scheduled ย้ายเป็น scheduled/
            (Reels 22:00 ยังต้องมือบางส่วน: fb_manual_pending)
    ↓
⑩ PUBLISH   launchd 12:15/21:15 → mark-published ย้าย scheduled/ → published/ + อัปเดต published_index.json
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
| ⑨ Schedule | รัน `fb_post.py` + `mark-scheduled` (หลัง STP OK) | เหมือน Claude | **OK ให้ยิงจริง** + เช็คตะกร้าในแอปมือถือ |
| ⑩ Publish | launchd ย้าย folder | launchd ย้าย folder | **กดโพสต์จริง** |

---

## Daily Cadence

| รอบ | เวลา (ICT) |
|-----|-----------|
| กลางวัน | 12:00 |
| เย็น | 21:00 |
| Reels (ทดลอง) | 22:00 |

2 package ต่อวัน ไม่ซ้ำ item_id และ product_type

---

## Scripts

| Script | ใช้ทำอะไร |
|--------|-----------|
| `pipeline.py prepare --date YYYY-MM-DD` | เลือกสินค้า + verify link + download ref + ref-512 + Sub ID link + skeleton JSON |
| `pipeline.py queue [--date YYYY-MM-DD]` | บอกว่า package ไหนรออะไร (AI caption/brief, Codex, STP) |
| `pipeline.py lint-caption --package <dir> --sync` | ตรวจ format caption + sync เข้า post.json |
| `pipeline.py render-brief --package <dir>` | render image-generation.md จาก brief.json |
| `pipeline.py assemble --handoff <file>` | สร้าง package หลัง Codex gen เสร็จ |
| `pipeline.py qa --source <dir> --check-only` | Structural QA (0 AI token) |
| `pipeline.py status` | ดูสถานะ queue ทั้งหมด |
| `verify_link.py --package <dir> --update` | ตรวจ affiliate link destination + บันทึกใน product.json |
| `overlay.py --package <dir>` | วาง text callout บน 4 รูป → annotated/ |
| `combined_preview.py` | สร้าง 2×2 grid สำหรับ QA (ไม่โพสต์) |
| `import_performance.py --csv <file>` | Import Shopee Affiliate report → data/performance.json |
| `run_scrape.py` | Scrape สินค้าจาก Shopee Affiliate session |
| `pipeline.py mark-scheduled --date YYYY-MM-DD` | ย้าย ready-to-post → scheduled หลัง STP ตั้งเวลา |
| `pipeline.py mark-published [--dry-run]` | ย้าย scheduled ที่เลยเวลาโพสต์ → published + อัปเดต index |
| `pipeline.py check-ready [--days 2]` | เช็คว่าทุกรอบ N วันข้างหน้ามี package แล้ว |
| `pipeline.py import-reports` | import CSV ใหม่ใน `click-reports/` (จำ hash ไฟล์) |
| `pipeline.py doctor` | health check อ่านอย่างเดียว (env, cookie, launchd, คิว, pack ค้าง) |
| `pipeline.py validate-queue` | ตรวจกฎใน queue (read-only) |
| `pipeline.py room-plates [room] [--force] [--approve ROOM\|all]` | gen/approve plate คลังห้อง (gen ทีละห้อง ดู rules/image.md) |
| `pipeline.py room-check --package <dir>` | เทียบรูป 4 ใบกับ plate ห้อง flag ใบที่ฉากหลุด |
| `pipeline.py video-pick --date D` | เลือก Reels candidate 1 ตัว/วันด้วย VSS |
| `pipeline.py weekly-report [--daily] [--fetch]` | รายงานผล click/order (launchd รันให้) |
| `pipeline.py rules <stage>` | พิมพ์กฎของ stage เดียว (core + stage + skill) |
| `pipeline.py handoff [--commit]` | สร้าง/commit docs/HANDOFF.md ปิด session |
| `fb_post.py photos\|reel --package <dir> [--live]` | ตั้งเวลาโพสต์ผ่าน Graph API (default dry-run) |

คำสั่งอื่น (`stats`, `offer-verify`, `video-prompt` ฯลฯ) ดู `python3 scripts/pipeline.py --help`; รายละเอียดแต่ละ stage อยู่ใน `rules/*.md`

---

## File Structure

```
output/
  research/
    01-scrapes/          ข้อมูลดิบจาก scrape
    02-candidates/       สินค้าที่กำลังพิจารณา (จัดตามวันโพสต์)
    03-qa-pending/       package รอ QA ภาพ
    00-archive/          candidate/package ที่ใช้ต่อไม่ได้ + เหตุผล
  ready-to-post/         package ผ่าน QA พร้อมตั้งเวลา (หลัง STP OK)
  scheduled/             package ที่ตั้งเวลาแล้ว รอ mark-published ย้ายไป published/
  published/             package ที่โพสต์แล้ว
  published_index.json   dedup index (item_id + product_type)

assets/rooms/          คลังห้อง 5 ห้อง plate ที่ STP approve (approved.json = hash) ดู rules/image.md
ops/launchd/           plist ของ lifecycle job (ติดตั้งด้วย scripts/install_launchd.sh)
videos/                คู่มือ/prompt ทำ Reels ด้วย Google Flow (manual)

config/
  room_plates.json       locked attributes ห้อง + mapping product_type -> room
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

## Tech Stack (ใช้อะไร ตรงไหน)

| Tech | ใช้ที่ไหน | ทำอะไร |
|---|---|---|
| **Python 3.15** (stdlib เป็นหลัก) | `scripts/*.py`, entry point `scripts/pipeline.py` | orchestrate ทุก step, gate, dedup, package |
| **SQLite** | `scripts/db/sqlite_repo.py` → `output/stp_aff.db` | product pool จาก scrape |
| **JSON files** | `output/published_index.json`, `data/performance.json`, `config/*.json` | dedup index, ผล click/order, keyword config |
| **Playwright + playwright-stealth** | `scripts/scraper.py` (experimental) | headless scrape Shopee Affiliate dashboard |
| **Bookmarklet / cookie export (JS)** | `scripts/js/bookmarklet.js`, `scripts/js/export_cookies.js` → `run_scrape.py --import` | ดึงข้อมูลจาก session ที่ login แล้ว |
| **Shopee Affiliate GraphQL** (requests + cookie) | `scripts/batch_link.py`, `.shopee_session.json` (gitignored) | สร้าง short link + Sub ID 4 field |
| **urllib redirect check** | `scripts/verify_link.py` + `output/link_verify_cache.json` | ตรวจ link ไปถึง item_id ถูกตัว (ไม่โหลดหน้า) |
| **Pillow** | `scripts/overlay.py`, `scripts/combined_preview.py`, `scripts/qa_assemble.py` | callout บนรูป, grid 2×2, dHash ตรวจรูปซ้ำ |
| **Fonts** Sriracha / Mali (OFL) | `assets/fonts/` | ตัวอักษร callout |
| **sips** (macOS) | ขั้น resize ref → `original/ref-512.webp` | ลด input token ของ image_gen |
| **Claude Code** + skills | `CLAUDE.md`, `.claude/skills/stp-*` | caption, image brief, visual QA + callout |
| **Codex** `image_gen` | `AGENTS.md`, `scripts/gen_images.py` | gen รูป UGC 4 shot จาก brief |
| **launchd** (macOS) | `ops/launchd/*.plist` → ติดตั้งที่ `~/Library/LaunchAgents/` ด้วย `scripts/install_launchd.sh` | รัน lifecycle job อัตโนมัติ (ตารางด้านล่าง) |
| **osascript** | `scripts/lifecycle.py` `notify()` | macOS notification จาก launchd job |
| **Shopee Affiliate CSV reports** | `click-reports/` → `scripts/import_performance.py` | click report + conversion report |
| **Google Flow** (manual) | `videos/` | ทำ video Reels จาก annotated/ |
| **pytest** | `tests/` → `.venv/bin/python -m pytest -q` (CI ใช้ตัวเดียวกัน) | test ทั้งหมด; บาง test ใช้ pytest fixture จึงรันด้วย `unittest` เฉยๆ ไม่ได้ |

**launchd jobs** (0 AI tokens, log ที่ `output/logs/<label>.log`, ถอนด้วย `scripts/uninstall_launchd.sh`):

| Label | เวลา (ICT) | คำสั่ง |
|---|---|---|
| `com.stp.picks.daily-shortlist` | 07:30 | `pipeline.py daily-shortlist --days-ahead 7 --min-days-left 4 --veto-hours 12 --mode first_sale --notify` |
| `com.stp.picks.check-ready` | 08:00 | `pipeline.py check-ready --days 2 --notify` |
| `com.stp.picks.reel-watch` | เมื่อ `~/Desktop/Personal/video-aff` เปลี่ยน + ทุก 15 นาที | `reel_watch.py` คลิปใหม่ -> 1080x1920 + caption -> `fb_post.py reel` 22:00 (live เมื่อ `REEL_AUTO_LIVE=1`) |
| `com.stp.picks.daily-report` | 08:00 | `pipeline.py weekly-report --daily --fetch --notify` |
| `com.stp.picks.dashboard-sync` | 08:15 | `scripts/dashboard_sync.py` |
| `com.stp.picks.weekly-report` | จันทร์ 09:00 | `pipeline.py weekly-report --fetch --notify` |
| `com.stp.picks.mark-published` | 12:15, 21:15 | `pipeline.py mark-published --notify` |
| `com.stp.picks.auto-prepare` | 19:35 | `pipeline.py auto-prepare` |
| `com.stp.picks.import-reports` | มีไฟล์ใหม่ใน `click-reports/` | `pipeline.py import-reports --notify` |

`--check-cookie` ไม่ได้เปิดใน job check-ready (เช็คสดด้วยมือเมื่อจำเป็น เพราะยิง GraphQL 1 call)

---

## Secret scan (repo เป็น public)

- เปิด pre-commit hook ครั้งเดียวต่อเครื่อง: `git config core.hooksPath .githooks`
- สแกนเอง: `python3 scripts/secret_scan.py --staged | --tree | --history`
- CI รัน `--tree` และ `--history` ทุก push/PR; ค่าตัวอย่างที่ตั้งใจให้ผ่านใส่ `# secret-scan: ignore` ท้ายบรรทัด
- ถ้าเจอ token หลุดจริง: revoke/regenerate ที่ต้นทางก่อน (ลบ commit ไม่ช่วย เพราะ repo public)

## Requirements

- Python 3.15+, Pillow, Playwright
- Claude Code CLI + Chrome MCP extension (Claude workflow)
- Codex with `image_gen` enabled (Codex workflow)
- Chrome: Shopee Affiliate session (background/headless)
- รัน test บน Mac (ครั้งเดียว): `python3 -m venv .venv && .venv/bin/pip install pytest requests Pillow numpy` แล้ว `.venv/bin/python -m pytest -q` (ชุดเดียวกับ `.github/workflows`; `.venv/` ถูก ignore แล้ว)
