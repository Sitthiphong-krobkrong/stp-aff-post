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
4. BRIEF     AI              เลือก hook + used_for → เติม brief.json → pipeline.py render-brief --package <dir>
                                                                     → rules/image.md + rules/hook-callout-guide.md
                             หลัง STP OK คำ 4 บรรทัด: pipeline.py approve-words --package <dir> --line "..." x4 (ไม่มี = gen ไม่ได้)
5. IMAGE     Codex           gen รูป 1 ก่อน แล้ว 2-4 แก้จากรูป 1 ตาม image-generation.md (Codex gen รูปอย่างเดียว)
6. QA        script + AI     pipeline.py qa --check-only → AI visual QA → callout 3 ชุด → STP เลือก → overlay
                                                                     → rules/qa-package.md
7. CAPTION   AI              3 ไฟล์ใช้ hook เดียวกัน: caption.txt (ลิงก์ A), reel-caption.txt (ลิงก์ -V), shopee-caption.txt
                             → pipeline.py lint-caption --package <dir> --sync; reel_caption.py lint <pack>
                                                                     → rules/caption.md
8. SCHEDULE  script + STP    หลัง STP OK รูป: pipeline.py approve-images <pack...> → schedule-batch <pack...> --live (ตั้งเวลา + ป้าย AI + verify)
                             --live บล็อกถ้ารูปเปลี่ยนหลัง OK หรือเช็คสต็อกเก่ากว่า 24 ชม. (--accept-stale-stock หลัง STP เช็คหน้าร้านเอง)
                             ห้ามรัน approve-words / approve-images ถ้า STP ยังไม่ได้ OK จริง
                             → ตะกร้า Shopee ขึ้นเองจาก affiliate link ใน caption; STP สุ่มเช็คในแอป FB 1-2 โพสต์/รอบ
                             → pipeline.py mark-scheduled --date D
8b. VIDEO    script + STP    pipeline.py video-pick --date D (VSS → video-candidate.md 1 ตัว/วัน)
                             → STP ทำ Reel ใน Google Flow เอง   → rules/video.md
9. PUBLISH   launchd         mark-published, import-reports, check-ready 08:00   → rules/lifecycle.md
```

เลือกสินค้าล่วงหน้า: `pipeline.py daily-shortlist --days-ahead 3 --notify` บันทึก `output/.handoff/shortlist-<date>.json`
ให้ STP veto ก่อน prepare (launchd 07:30 ทุกวัน)

เวลา + token ทุกรอบ: `pipeline.py run-log --days N` (log ที่ `output/logs/run_log.jsonl`; script = 0 token,
codex นับจาก "tokens used", null = ไม่รู้; token ของ Claude Code session ดูจาก /usage)

ทำทีละ stage ให้ครบทุก pack ก่อนไป stage ถัดไป (brief ทุก pack → Codex ครั้งเดียว → QA ทุก pack → caption ทุก pack)

## Handoff + report + budget (STP 22 ธ.ค., ใช้ทั้ง Claude และ Codex)

- **ส่งงานให้ agent อื่น (Codex, session ใหม่): ไม่เกิน 15 บรรทัด** ต้องมี: เป้าหมาย, ไฟล์ที่ต้องอ่าน, สิ่งที่ STP ตัดสินแล้ว, สิ่งที่ห้ามทำ, เสร็จเมื่อไหร่
  กฎที่มีใน md แล้วให้ชี้ไปที่ไฟล์ (เช่น `pipeline.py rules <stage>`) ห้ามก๊อปมาวางซ้ำ
- **รายงานผล: ไม่เกิน 10 บรรทัด** รายละเอียดยาวเขียนลงไฟล์ (เช่น pack folder, docs/) แล้วชี้ path
- **Gate งบ token/เวลา (วางแผนไว้ ยังไม่เปิดใช้ ยังไม่มีโค้ด):** เช็คหลังจบแต่ละ step; ใช้ถึง 80% ของ cap = เตือน; ถึง 100% = หยุดแล้วถาม STP
  cap เวลา = 15 นาทีต่อ 2 pack; cap token = ตัวเลขที่วัดจริงของ 2 pack วันที่ 26 ธ.ค. + 20% (ยังไม่มีตัวเลข: วัดด้วย `pipeline.py run-log` / `scripts/usage_log.py`)

## ตัด session หลัง brief (แผนลด token ข้อ 1)

- Session A: หาสินค้า > การ์ดเรื่อง > STP OK คำ > offer > brief > เขียน handoff (ไม่เกิน 15 บรรทัด ชี้ path ของ pack ไม่ลอกเนื้อหา)
- Session B: `build-pack` > ดูแผ่นรวม > แก้ > ตั้งเวลา (หลัง STP OK)
- แก้หลัง STP ดูรูปเกิน 1 รอบ หรือ context เกิน 150k = เปิด session ใหม่
- `docs/HANDOFF.md` ไม่เกิน 8 KB: เฉพาะสถานะปัจจุบัน + งานค้าง (ของเก่าดูจาก git history)

## Daily posting cadence

- เตรียม 2 สินค้าไม่ซ้ำกันต่อวัน สำหรับรอบ 12:00 และ 19:30 (Asia/Bangkok) + Reel 20:30 จาก 1 ใน 2 ตัว (video candidate) — ค่าอยู่ที่ `POST_TIMES` ใน `scripts/pipeline.py`
- กำหนดหนึ่งสินค้าต่อหนึ่งรอบ และเขียนรอบเป้าหมายไว้ใน package
- ตรวจ listing, affiliate link และ commission จากแหล่งข้อมูลจริงก่อนเลือก

## Hard boundaries

- ตั้งเวลาโพสต์ล่วงหน้าหลัง package ผ่าน QA เท่านั้น (fb_post.py --live ต้องได้ OK จาก STP); ห้ามเผยแพร่ทันที
- caption ต้องมี affiliate link เสมอ (fb_post.py ไม่ยิงถ้าไม่มี)
- image post สูงสุด 2/วัน (12:00, 19:30 เท่านั้น; Reel 20:30 แยก) และห้ามสินค้า/caption ซ้ำภายใน 14 วัน
  — fb_post.py บังคับทั้งจาก package ในเครื่องและคิว scheduled บน Page; check-ready แสดง over_limit
- ลำดับตั้งเวลา/ตะกร้า Shopee/ป้าย AI: ดู `rules/lifecycle.md` (อ่านก่อนแตะ fb_post.py)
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
