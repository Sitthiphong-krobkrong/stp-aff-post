# Schedule / Publish / Performance

## Schedule + publish

- รอบโพสต์ 12:00, 19:30 (Reel 20:30): หลัง STP OK Agent รัน `.venv/bin/python scripts/pipeline.py schedule-batch <pack...> --live`
  (default = dry-run) ตั้งเวลา + ป้าย AI + verify ทุก pack ในคำสั่งเดียว; FAIL = แก้ตามเหตุผลแล้วรันคำสั่งเดิมซ้ำ (โพสต์ที่มี id แล้วไม่สร้างใหม่)
  โพสต์ที่มาแทนโพสต์เดิม (`--replaces`) ยังใช้ `fb_post.py photos` ทีละ pack; แล้ว `python3 scripts/pipeline.py mark-scheduled --date YYYY-MM-DD` (ready-to-post → scheduled)
- STP ตรวจโพสต์ใน Facebook; แก้/ยกเลิกก่อนเวลาเผยแพร่หากพบปัญหา
  ถ้ายกเลิกโพสต์ ให้ย้าย package ออกจาก scheduled/ ก่อนถึงเวลานั้น
- หลังเวลาโพสต์ launchd รัน `mark-published` ย้าย scheduled/ → published/ + อัปเดต `published_index.json` ให้เอง
  Agent ไม่ต้องย้ายเองหรือถามสถานะความพร้อม

## ตั้งเวลา Reel จาก folder (`scripts/schedule_reels.py`)

- ใช้กับคลิปใน `output/reels-drive/2-ready/<YYYY-MM-DD>-<ชื่อ>/` (`final.mp4` + `caption-reel.txt`) เวลา default 12:00
- `.venv/bin/python scripts/schedule_reels.py` = dry-run ทุก folder; ยิงจริง = ระบุ folder + `--live` (ต้องได้ OK จาก STP)
- ส่งป้าย AI (`is_ai_generated`) ไปพร้อมกัน; ตะกร้า Shopee กับสต็อกไม่มีใน API ให้ STP เช็คเอง
- ยิงแล้วเขียน `fb-reel.json` ใน folder กันโพสต์ซ้ำ; ค้างกลางทาง = เช็ค Business Suite ก่อนลบไฟล์
- ครั้งแรกยิง 1 folder แล้วให้ STP เช็คในแอปก่อนยิงที่เหลือ

## ลำดับต่อโพสต์ + ตะกร้า Shopee (ย้ายมาจาก core.md)

- ลำดับต่อโพสต์: API ตั้งเวลา + ป้าย AI (ตะกร้าขึ้นเอง ไม่มีงานค้างของ STP สำหรับ photo post)
  โพสต์ที่เคยปักตะกร้าด้วยมือ ("ปรับแต่ง") แล้วอย่าแก้ผ่าน API (ตะกร้าหาย — ทดสอบ 10 ธ.ค. 2026);
  ถ้าแก้ข้อความโพสต์ที่ตะกร้าขึ้นเองแล้ว ต้องเช็คในแอปมือถือว่าตะกร้ายังอยู่; Reels ยังมี fb_manual_pending ตามเดิม
- ตะกร้าอาจไม่แสดงใน Business Suite บน desktop — เช็คในแอป Facebook บนมือถือก่อนสรุปว่าตะกร้าหาย

## Lifecycle automation (launchd, 0 AI tokens)

| Job | เวลา | คำสั่ง |
|---|---|---|
| `com.stp.picks.daily-shortlist` | 07:30 | `pipeline.py daily-shortlist --days-ahead 7 --min-days-left 4 --veto-hours 12 --mode first_sale --notify` |
| `com.stp.picks.check-ready` | 08:00 | `pipeline.py check-ready --days 2 --notify` แจ้งเตือนถ้ารอบไหนยังไม่มี package (เช็ค cookie สดเอง: `--check-cookie`) |
| `com.stp.picks.reel-watch` | เมื่อ folder video-aff เปลี่ยน + ทุก 15 นาที | `reel_watch.py` คลิป Flow -> match pack -> 1080x1920 + caption -> `fb_post.py reel` 20:30 (ตั้งจริงเมื่อ `REEL_AUTO_LIVE=1`; ไม่มีลิงก์ -V = ไม่โพสต์ แจ้ง STP) |
| `com.stp.picks.daily-report` | 08:00 | `pipeline.py weekly-report --daily --fetch --notify` |
| `com.stp.picks.dashboard-sync` | 08:15 | `scripts/dashboard_sync.py` |
| `com.stp.picks.weekly-report` | จันทร์ 09:00 | `pipeline.py weekly-report --fetch --notify` |
| `com.stp.picks.auto-prepare` | 19:35 | `pipeline.py auto-prepare` |
| `com.stp.picks.mark-published` | 12:15, 21:15 | `pipeline.py mark-published --notify` |
| `com.stp.picks.import-reports` | ไฟล์ใหม่ใน `click-reports/` | `pipeline.py import-reports --notify` |

- plist ต้นฉบับอยู่ที่ `ops/launchd/`; ติดตั้ง `scripts/install_launchd.sh` / ถอน `scripts/uninstall_launchd.sh`
- log: `output/logs/<label>.log`

## Performance tracking

- Export จาก Affiliate Portal ทั้ง **Click report** และ **Conversion report** (click report ไม่มี order)
  วางใน `click-reports/` → launchd import ให้เอง (เฉพาะไฟล์ใหม่/เปลี่ยน)
  manual: `python3 scripts/import_performance.py --rebuild --csv click-reports/<click>.csv click-reports/<conversion>.csv`
- import ซ้ำได้ (จำ click id / order id); แยก `clicks_facebook` กับ `clicks_other` (Others มักเป็น self-click)
- Conversion report ถูก attribute ระดับ order -> `data/orders.json` (post item + variant จาก Sub ID, pack, organic?)
  ดูสรุป: `python3 scripts/order_attribution.py --show`; weekly/daily report section 4 ใช้ข้อมูลนี้
  non-organic: ใส่ `order_ids` (หรือ `items`) ใน `data/report_exclusions.json`; order ก่อนเวลาโพสต์/Sub ID ไม่ชี้โพสต์ ถูกตัดอัตโนมัติ
- ถ้าคอลัมน์ Conversion report ไม่ตรง ให้รัน `--show-columns` แล้วเพิ่มชื่อ column ในสคริปต์
