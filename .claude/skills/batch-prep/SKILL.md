---
name: batch-prep
description: เตรียมโพสต์ FB ล่วงหน้า N วันรวดเดียว (scrape → veto → pack → dry-run → ตั้งเวลา) ใช้เมื่อ STP สั่ง "เตรียม batch", "เติมคิว N วัน", "หาสินค้าเพิ่ม"
---

# Batch prep (N วัน)

อ่าน `rules/core.md` + `rules/select.md` ก่อน; caption/brief/QA ใช้ skill ของ stage นั้น (อ่านเฉพาะตอนถึง step)
ทุก step ทำ **ทุก pack ในรอบเดียว** แล้วค่อยไป step ถัดไป

## Flow

| # | ทำอะไร | คำสั่ง / ผลลัพธ์ |
|---|---|---|
| 1 | หาช่องว่าง | `python3 scripts/pipeline.py check-ready --days N` → ช่องที่ยังไม่มี pack (12:00 / 21:00) |
| 1.5 | **offer + ลิงก์ -V ครั้งเดียวต่อ batch (ตอนเริ่ม)** | หลังเลือกสินค้าครบ รัน `python3 scripts/offer_snippet.py --week <N วัน> \| pbcopy` ให้ STP paste ครั้งเดียว (ได้ link A/B + -V + ราคา/คอม/สต็อกของทุก pack ใน batch) แล้ว `offer_apply.py`; ห้ามดึง offer/ลิงก์ทีละ pack ระหว่างทำงาน |
| 2 | snippet ตัวเดียวให้ STP | `python3 scripts/offer_snippet.py --link-date <วันว่างแรก> [--pick <product_type> ...] [--keywords "คำ:Slug" ...] \| pbcopy` → STP เปิด affiliate.shopee.co.th → Console → Cmd+V → Enter (~40 วิ) |
| 3 | import | `python3 scripts/run_scrape.py --import "<~/Downloads/offer-scrape-*.json ล่าสุด>"` ดู `debug.requests` ถ้า count=0 |
| 4 | gate + dedup + veto | `pipeline.shortlist(count=..., spares=0)` (veto = `config/veto.json`, override รายตัว = `config/gate_override.json` เมื่อ STP สั่งเท่านั้น) |
| 5 | ให้ STP veto | ตาราง: ช่อง / สินค้า / ราคา / ขาย / ค่าคอม (฿) / rating / มี link ไหม — ห้ามซ้ำประเภทในวันเดียวกันและข้ามวัน; ถ้าผ่านไม่พอ เปลี่ยนหมวดแล้ววนกลับข้อ 2 |
| 6 | prepare | `pipeline.py prepare --date <D> --count <≤2> --items <ids>` แล้วตั้ง `product_type`, `target_post_date/slot`, `sub_id_*` ใน product.json + post.json |
| 7 | link | `.venv/bin/python scripts/browser_link.py --apply <offer-scrape.json> --package <dirs>` (ไม่มี link → `offer_snippet.py --links-only --pick <product_type> \| pbcopy` เอง แล้วบอก STP แค่ paste; ห้ามส่งคำสั่งที่มีเลข id ยาวในแชท — ถูกซ่อนเป็นเลขบัตร) |
| 8 | caption | skill caption → `caption.txt` → `pipeline.py lint-caption --package <dir> --sync` |
| 9 | brief + gen | เติม `brief.json` → `pipeline.py render-brief --package <dir>` → `python3 scripts/gen_images.py --handoff output/.handoff/handoff-<D>.json --run` (background) |
| 10 | QA + overlay | `scripts/combined_preview.py --images <dir>/generated/0*.png --output-dir <scratch>` ดู 1 call → callouts ใน post.json → `.venv/bin/python scripts/overlay.py --package <dir>` → `pipeline.py qa --source <dir> --check-only` ต้อง ok |
| 11 | ready-to-post | `cp -R <dir> output/ready-to-post/<D>_<HHMM>-<slug>` แล้ว `pipeline.py check-ready --days N` |
| 12 | dry-run | `.venv/bin/python scripts/fb_post.py photos --package <ready dir>` ต้อง ok, เวลา + ลำดับรูปถูก |
| 13 | ถาม STP | ส่ง preview + ตาราง แล้วรอ OK **ทุกครั้ง** |
| 14 | live | `fb_post.py photos --package <dir> --live` (ติดป้าย AI ให้เอง) → verify ผ่าน Graph (is_published=false, เวลา, จำนวนรูป, link) → `pipeline.py mark-scheduled --date <D>` |
| 15 | ส่งต่อ STP | เตือนกด "ปรับแต่ง" ปักตะกร้าในแอป FB มือถือ แล้ว `fb_post.py manual-done --package <dir>` |

## Guardrails (ห้ามข้าม)
- รูปโพสต์สูงสุด 2/วัน (12:00, 21:00); ห้ามโพสต์สินค้าหรือ caption ซ้ำใน 14 วัน (fb_post บังคับให้แล้ว)
- ห้ามแก้โพสต์ผ่าน API หลัง STP ปักตะกร้าแล้ว (ตะกร้าหาย)
- ห้ามพิมพ์/log/commit token หรือ cookie (`.env` mode 600, git-ignored)
- ถาม STP ก่อน `--live` และก่อน `git push` เสมอ; commit ในเครื่องได้
- Shopee: ห้าม headless/requests ยิง GraphQL และห้ามหลบ anti-bot/CAPTCHA — ใช้ snippet ใน Chrome ของ STP เท่านั้น
- ห้ามอาหาร/ของกิน และตัวละครลิขสิทธิ์ (ถาม STP ก่อน)

## ประหยัด token
- ไม่อ่าน log ยาว: กรองด้วย `grep`/`tail`; ดูรูปผ่าน combined-preview 1 call ต่อ pack
- gen รูปรัน background แล้วทำ step อื่นระหว่างรอ
- รายงาน STP สั้น: ผลลัพธ์ + ตาราง + คำถามเดียว
