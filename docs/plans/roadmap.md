# Roadmap — STP Picks optimization + dashboard

> สถานะ: **เก็บไว้ก่อน (ยังไม่ implement)** — บันทึก 10 ธ.ค. 2026
> ทุก phase: commit แยก, มี test, ถาม STP ก่อน push/install

---

## 1. Optimization roadmap (Phase A–D)

เป้า: ทำ 1 ชิ้นจาก ~15–20 นาที เหลือ ~8–12 นาที และลด token ต่อชิ้น

### Phase A — STP ทำเอง (ใช้ token น้อย)
- [ ] export cookie Shopee ใหม่ → `.shopee_session.json` แล้วเช็คด้วย `pipeline.py check-ready --check-cookie`
- [ ] export Conversion report → วางใน `click-reports/` (launchd import ให้)
- [ ] review `docs/reach-plan-trash-bin.md`

### Phase B — optimize ที่เหลือ
| # | งาน | ผลที่คาด |
|---|---|---|
| B1 | `codex exec` อัตโนมัติหลัง `render-brief` (ทดสอบแล้ว: image_gen ใช้ได้ใน exec mode, ~39 วินาที/รูป; ยังต้องเทสต์ `-i ref-512.webp`) | ลดเวลารอ handoff 5–15 นาที/ชิ้น |
| B2 | QA auto: launchd ดู `generated/` ครบ 4 รูป → combined-preview + `qa --check-only`; เพิ่ม `apply-callouts` (overlay + image_paths + assemble) | ~2–4k token/pack |
| B3 | แยก model ตามงาน (เล็ก = กลไก, ใหญ่ = caption/brief/visual QA) | ลดค่าใช้จ่าย |

### Phase C — หาสินค้า
- sync repo ให้ตรงกับคิว Facebook
- scrape หมวดใหม่ → gate + dedup → ส่ง shortlist ให้ STP OK
- prepare slot 13 ธ.ค. 21:00 ถึง 16 ธ.ค. (~7 ชิ้น)

### Phase D — ทีหลัง (ใช้แรงเยอะ)
- ขยาย pool (rating/sales) — ดูแผน `docs/plans/graphql-scrape.md` (`--pages` + `pool_coverage.py` ทำแล้ว; รอทดลองบน Mac)
- วิเคราะห์ Conversion report แล้วปรับ gate / หมวดสินค้า

### Batch mode A — เตรียมทีเดียว 3–4 วัน (เป้าหมายถัดไป)
แนวคิด: นั่งทำรอบเดียวต่อครั้ง ได้ 6–8 โพสต์ + 3–4 Reels แล้วให้ Facebook ตั้งเวลาเอง → Mac ไม่ต้องเปิดค้าง

```
daily-shortlist (07:30, veto ได้) → prepare --date D1..D4 → caption/brief ทุก pack
→ gen_images --run → QA → video-pick ทุกวัน
→ fb_post.py photos/reel (Graph API, scheduled_publish_time) → mark-scheduled
```

- ข้อจำกัด: scheduled_publish_time ต้องอยู่ 10 นาที – 30 วัน; Reels API 30 โพสต์/24 ชม.
- สิ่งที่ยังต้องมี Mac: Sub ID link (console snippet ใน Chrome ที่ login), codex image gen, QA
- ทีหลัง: ย้าย job ที่ไม่ต้องใช้ browser (mark-published, check-ready, import-reports, notify) ไป VPS หรือ
  Cloudflare Workers cron + แจ้งเตือนทาง LINE/Telegram แทน macOS notification
- ทางระยะยาวของ link: Shopee Affiliate Open API (generateShortLink + subIds) — ขอ AppID/Secret

---

## 2. Web dashboard บน Cloudflare (ไอเดีย)

```
Mac (launchd + pipeline.py)                 Cloudflare
  |  push ข้อมูลหลังแต่ละ job               +---------------------------+
  +-- queue / scheduled / performance ----> | D1 (SQLite) / R2 (รูป)    |
                                            | Workers (API)             |
  <-- action: approve shortlist, mark ---   | Pages (dashboard)         |
                                            | Access (login เฉพาะ STP)  |
                                            +---------------------------+
```

| ทางเลือก | รายละเอียด | ข้อดี / ข้อเสีย |
|---|---|---|
| **A. Dashboard read-only** | Pages แสดง queue, slot ว่าง, click/order ต่อโพสต์, สถานะ cookie; Mac sync ขึ้นหลังแต่ละ job | ง่ายสุด, 0 AI, ดูบนมือถือได้แทนถาม AI |
| **B. A + action** | approve shortlist, เลือก/ตัดสินค้า, mark posted จากเว็บ; Mac pull ไปทำต่อ | ลดรอบคุยกับ AI; ต้องมี API + auth |
| **C. ย้าย pipeline ขึ้น cloud** | Workers Cron ทำ scrape/link แทน Mac | ไม่ต้องเปิด Mac แต่ติด cookie Shopee, Playwright, Codex ที่ต้องรันบน Mac — ยังไม่คุ้ม |

**แนะนำ:** A ก่อน แล้วค่อยต่อ B — stack: Pages (Angular หรือ HTML เบาๆ) + Workers + D1 + R2 + Access

**ถ้าทำต่อ:** design doc ละเอียด (schema, API, security, ค่าใช้จ่าย) ก่อน implement
