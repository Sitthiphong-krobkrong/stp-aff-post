# Core rules (อ่านทุก session)

## Mission

Agent ทำงานตั้งแต่เลือกสินค้า ตรวจข้อมูล สร้างรูป/caption จนส่ง package ที่ผ่าน QA; STP ทำทั้งการตั้งเวลาและตรวจ scheduled posts ใน Facebook ก่อนเผยแพร่

## Flow — ใครทำ (script = 0 AI tokens)

```
1. SCRAPE    script/browser  ดึงสินค้า+รูป+link เข้า DB            → rules/select.md
2. PREPARE   script          pipeline.py prepare --date D [--mode first_sale]
                             shortlist → gates → dedup → verify link → download ref
                             → ref-512.webp → Sub ID link + verify → skeleton product/post/brief.json
3. QUEUE     script          pipeline.py queue --date D  (บอกว่า pack ไหนรอใคร)
4. CAPTION   AI              เขียน caption.txt → pipeline.py lint-caption --package <dir> --sync
                                                                     → rules/caption.md
5. BRIEF     AI              เติม brief.json → pipeline.py render-brief --package <dir>
                                                                     → rules/image.md
6. IMAGE     Codex           image_gen ตาม prompt ใน image-generation.md
7. QA        script + AI     pipeline.py room-check + qa --check-only → AI visual QA + callout → overlay.py
                                                                     → rules/qa-package.md
8. SCHEDULE  script + STP    fb_post.py photos --package <dir> --live (ตั้งเวลา + ป้าย AI อัตโนมัติ)
                             → ตะกร้า Shopee ขึ้นเองจาก affiliate link ใน caption (ยืนยัน 11 ธ.ค. 2026:
                               XF36, HOMEBERG, ม่าน) ไม่ต้องปักมือ; STP สุ่มเช็คในแอป FB บนมือถือ 1-2 โพสต์/รอบ
                             → pipeline.py mark-scheduled --date D
8b. VIDEO    script + STP    pipeline.py video-pick --date D (VSS → video-candidate.md 1 ตัว/วัน)
                             → STP ทำ Reels ใน Google Flow เอง, โพสต์ 22:00   → rules/video.md
9. PUBLISH   launchd         mark-published 12:15/21:15, import-reports, check-ready 08:00
                             (check-ready เตือนวันที่ยังไม่มี video candidate) → rules/lifecycle.md
```

เลือกสินค้าล่วงหน้า: `pipeline.py daily-shortlist --days-ahead 3 --notify` บันทึก `output/.handoff/shortlist-<date>.json`
ให้ STP veto ก่อน prepare (launchd 07:30 ทุกวัน)

เวลา + token ทุกรอบ: `pipeline.py run-log --days N` (log ที่ `output/logs/run_log.jsonl`; script = 0 token,
codex นับจาก "tokens used", null = ไม่รู้; token ของ Claude Code session ดูจาก /usage)

ทำทีละ stage ให้ครบทุก pack ก่อนไป stage ถัดไป (caption ทุก pack → brief ทุก pack → Codex ครั้งเดียว → QA ทุก pack)

## Daily posting cadence

- เตรียม 2 สินค้าไม่ซ้ำกันต่อวัน สำหรับรอบ 12:00 และ 21:00 (Asia/Bangkok) + Reels 22:00 จาก 1 ใน 2 ตัว (video candidate) — ค่าอยู่ที่ `POST_TIMES` ใน `scripts/pipeline.py`
- กำหนดหนึ่งสินค้าต่อหนึ่งรอบ และเขียนรอบเป้าหมายไว้ใน package
- ตรวจ listing, affiliate link และ commission จากแหล่งข้อมูลจริงก่อนเลือก

## Hard boundaries

- ตั้งเวลาโพสต์ล่วงหน้าหลัง package ผ่าน QA เท่านั้น (fb_post.py --live ต้องได้ OK จาก STP); ห้ามเผยแพร่ทันที
- caption ต้องมี affiliate link เสมอ (fb_post.py ไม่ยิงถ้าไม่มี)
- image post สูงสุด 2/วัน (12:00, 21:00 เท่านั้น; Reels 22:00 แยก) และห้ามสินค้า/caption ซ้ำภายใน 14 วัน
  — fb_post.py บังคับทั้งจาก package ในเครื่องและคิว scheduled บน Page; check-ready แสดง over_limit
- ลำดับต่อโพสต์: API ตั้งเวลา + ป้าย AI (ตะกร้าขึ้นเอง ไม่มีงานค้างของ STP สำหรับ photo post)
  โพสต์ที่เคยปักตะกร้าด้วยมือ ("ปรับแต่ง") แล้วอย่าแก้ผ่าน API (ตะกร้าหาย — ทดสอบ 10 ธ.ค. 2026);
  ถ้าแก้ข้อความโพสต์ที่ตะกร้าขึ้นเองแล้ว ต้องเช็คในแอปมือถือว่าตะกร้ายังอยู่; Reels ยังมี fb_manual_pending ตามเดิม
- ตะกร้าอาจไม่แสดงใน Business Suite บน desktop — เช็คในแอป Facebook บนมือถือก่อนสรุปว่าตะกร้าหาย
- ต้องเหลือเวลาพอให้ STP ตรวจ แก้ หรือยกเลิก scheduled post ก่อนถึงเวลา
- ห้าม invent ราคา, ค่าคอม, รีวิว, คุณสมบัติที่ไม่มีในข้อมูลต้นทาง
- ห้ามใช้รูปจาก listing โดยตรง — ต้อง gen รูปใหม่เสมอ
- ห้ามใส่ secret / password ในโค้ดหรือ commit
- เมื่อต้องให้ STP ทำอะไร: เขียนคำสั่ง/ขั้นตอนแบบ copy-paste ได้ครบในข้อความนั้นเลย ห้ามอ้าง "คำสั่งก่อนหน้า" และห้ามพึ่ง clipboard
  อย่างเดียว; ห้ามให้ STP ไปหาข้อมูลที่ script/API ดึงเองได้ (ราคา, คอม, สต็อก) — แก้ snippet/script ให้ดึงแทน
- **ห้ามเปิดหน้าเว็บให้เห็นบนจอหรือสลับหน้าต่าง/แท็บ Chrome ของ STP**
  ใช้ CLI, API หรือ browser headless/background เท่านั้น
  ถ้า session Affiliate ทำเบื้องหลังไม่ได้ ให้บันทึก blocked/QA pending
- งานที่มีคำสั่ง script แล้ว ให้รันคำสั่งแล้วอ่านผล JSON — ห้ามทำซ้ำด้วยการคิดเอง

## File structure

```
output/
├── published_index.json          ← dedup index (lifecycle อัปเดตให้)
├── .handoff/handoff-<date>.json  ← output ของ prepare; queue อ่านจากที่นี่
├── research/
│   ├── 00-archive/               ← candidate ซ้ำ/ใช้ไม่ได้/archive แล้ว
│   ├── 01-scrapes/               ← raw scrape data + prepare-<date>/<item-id>-<slug>/ (package ที่ prepare สร้าง)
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
├── published/<date>-<product>/
└── logs/                         ← log ของ launchd jobs

<package>/
├── product.json
├── post.json
├── brief.json                    ← AI เติม (creative เท่านั้น)
├── image-generation.md           ← render จาก brief.json
├── caption.txt
├── original/                     ← ref images (ห้ามโพสต์) + ref-512.webp
├── generated/                    ← clean images (ไม่มี text)
└── annotated/                    ← images + callout (ใช้โพสต์ Facebook)
```
