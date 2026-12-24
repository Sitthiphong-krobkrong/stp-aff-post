# Video production

- **Manual workflow เท่านั้น** — ไม่ต้อง automate; ดูรายละเอียดใน `videos/README.md`
- **Input**: 4 ภาพจาก `annotated/` ตามลำดับ อัปโหลดเข้า Google Flow ด้วยตนเอง
- **Prompt**: ใช้ Universal Master Prompt จาก `videos/UNIVERSAL_VIDEO_PROMPT.md` ทั้งชุด ห้ามแก้
- **Settings**: Aspect Ratio 9:16, single generation, output 1, 10–15s เท่านั้น
- **Publishing**: 19:30 Photo Post, 20:30 Facebook Reel (ยังทดลองอยู่)
- **Credits**: ~12–24 credits/generation; ตรวจก่อน generate; ห้าม regen โดยไม่จำเป็น
- ห้าม implement video automation เว้นแต่ STP สั่งชัดเจน
- **Video candidate — 1 ตัวต่อวัน:** รัน `pipeline.py video-pick --date D` (script `scripts/vss.py`, 0 AI tokens)
  ให้คะแนน VSS ตาม `videos/PRODUCT_SELECTION.md` → เขียน `video_suitability_tier`, `vss_score`, `video_recommended`
  ลง product.json และวาง `video-candidate.md` ใน package ที่ได้คะแนนสูงสุด
  ไม่มี `"vss"` ใน product.json = ใช้ category baseline (heuristic); ใส่ `"vss": {visual, reference, consistency,
  lifestyle, independence}` เมื่อต้องการคะแนนละเอียด
  ถ้าทุกตัว < 60 (ต่ำกว่า Tier B) script ไม่เลือกและ `--notify` แจ้ง STP
- **video-flow.md (STP สั่งให้ทำ):** `pipeline.py video-flow <pack>` สร้าง video-flow.md ใน pack (ลำดับอัปโหลด, Universal prompt verbatim, shot list + ข้อความไทยบนจอ, hook, CTA) — template ล้วน 0 tokens; ยังต้องอัปโหลดและกด generate เอง
- **Reels hands-on ขั้นต่ำ (`scripts/video_ingest.py`, 0 tokens):** Google Flow ยังไม่มี API ต้องกด generate เอง แต่ขั้นอื่นให้ script ทำ
  - `video_ingest.py handoff <pack>` สร้าง `video-flow.md` + `prompt.txt` ใน `output/.handoff` และพิมพ์คำสั่ง pbcopy/open
  - `video_ingest.py ingest <pack>` หา .mp4 ใหม่ใน ~/Downloads -> QA (duration, 9:16, ขนาด, codec ด้วย ffprobe) -> ย้ายเป็น `<pack>/video.mp4`
  - `video_ingest.py qa <file>` ตรวจไฟล์เดี่ยว; `video_ingest.py stage <pack>` ดูสถานะ (แสดงใน `pipeline.py status` ด้วย)
  - script ไม่ยิง Facebook เอง: หลัง ingest ผ่านจะพิมพ์คำสั่ง `fb_post.py reel` แบบ dry-run ให้ STP ตรวจก่อน `--live`
- **Sub ID ช่อง Reels `-V` (แยกจากลิงก์โพสต์รูป):** Reels ใช้ลิงก์ Sub ID `STPPicks-<Type>-<item_id>-FB<date>-V` (ยังมี item ID)
  - สร้างใน snippet เดียวกับลิงก์โพสต์รูป: `offer_snippet.py --week` ใส่ลิงก์ -V ให้ pack ที่ `video_recommended` (รัน `video-pick` ก่อน) และยังไม่มี `video_sub_id`; `offer_snippet.py --videos` = เฉพาะ -V
  - `offer_apply.py` เก็บลง product.json `video_affiliate_link` / `video_sub_id` (ไม่ทับลิงก์/sub_id/ab_variant ของรูป และไม่แตะ post.json); pack ที่ตั้งเวลาแล้วแตะได้เฉพาะ -V
  - `fb_post.py reel` ใช้ `reel_caption` (แทนลิงก์รูปด้วย -V) และ fail closed ถ้าไม่มี/Sub ID ไม่ลงท้าย -V; โพสต์รูปห้ามใช้ -V (`sub_id_problem`)
  - -V ไม่เข้า auto-tune; weekly report ตาราง 2b แยก รูป A / รูป B / FB Reels + Flow credits (default 50/คลิป, override `video_credits` ใน product.json) ต่อคลิก/ต่อ order
  - Shopee Video: ดู `videos/SHOPEE_VIDEO_CHECKLIST.md` (ติดสินค้าในแอป ยอดอยู่ในระบบ Shopee ไม่มี Sub ID)
- **Auto Reels จาก folder (`scripts/reel_watch.py`, launchd `com.stp.picks.reel-watch`):** STP ลากคลิป Flow ลง `~/Desktop/Personal/video-aff` (override `REEL_VIDEO_DIR`) แล้ว watcher ทำต่อเอง
  - ตั้งชื่อไฟล์ให้มี product_type / slug ของ pack (เช่น `wall-shelf.mp4`) หรือ item_id; ไม่ตรงแต่มี pack `video_recommended` ที่ยังไม่มี Reel ตัวเดียวจะใช้ตัวนั้น; กำกวม = ไม่เดา แจ้ง STP
  - ผ่าน QA (`video_ingest.check`) -> transcode 1080x1920 -> `output/shopee-video/<date>-<slug>.mp4` + `<pack>/video.mp4` + `.shopee.txt` + `.facebook.txt` (caption จาก pack แทนลิงก์ด้วย -V, ผ่าน caption lint)
  - ไม่มีลิงก์ -V = ห้ามโพสต์; watcher ตั้ง `reel_planned` ใน product.json (ให้ `offer_snippet.py --week/--videos` ใส่ลิงก์ -V), สร้าง snippet แล้วแจ้ง STP คำสั่ง copy-paste; หลัง `offer_apply.py` รอบถัดไปไปต่อเอง
  - slot = 20:30 ว่างถัดไป (`fb_post.py reel --date`); guard เดิมของ fb_post ยังอยู่ครบ (ไม่ตั้งซ้ำ, Sub ID -V, หน้าต่าง 10 นาที-30 วัน)
  - ตั้งเวลา Facebook จริงเฉพาะเมื่อ `REEL_AUTO_LIVE=1` ใน `.env` (ไม่มี = dry-run + แจ้ง ntfy พร้อมคำสั่ง `--live`); ปักตะกร้า/ป้าย AI ยังเป็นงาน STP (`MANUAL_TODO`)
  - state: `output/.handoff/reel_watch.json`; log: `output/logs/com.stp.picks.reel-watch.log`
