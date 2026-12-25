# Drive sync (รูปไว้ทำ Reel จากมือถือ)

หลัง auto_gen (19:35) QA ผ่าน -> อัปรูปไม่มีตัวหนังสือของ pack ที่เลือกทำ Reel ขึ้น Google Drive แล้ว ntfy. ล้มก็ไม่บล็อก pipeline (แค่ ntfy เตือน)

```
<DRIVE_FOLDER>/
  1-todo/<pack>/    รอทำคลิป
  2-ready/<pack>/   มีคลิปแล้ว รอโพสต์
  _done/<pack>/     โพสต์ Reel แล้ว
  _old/<pack>/      เลิกใช้

<pack>/ (layout ba-v1)
  flow/   1-start.png  2-end.png  prompt.txt (ไม่มีเสียง)
  meta/   1-start.png  prompt.txt (มี voice-over)  voice.txt
  reel-caption.txt  shopee-caption.txt  PHONE.txt  extra/
```

- pack ที่เลือกทำ Reel = `video_recommended` / `reel_planned` / มีลิงก์ -V ; `--package` สั่งเองไม่กรอง
- ทุก 15 นาที (launchd `com.stp.picks.reel-final` -> `--watch`): ต่อคลิปใหม่ + ย้าย 2-ready ; ติดตั้งเฉพาะตัวนี้: `PYTHON=$PWD/.venv/bin/python scripts/install_launchd.sh com.stp.picks.reel-final` (ต้องมี numpy; ไม่เขียนทับ final.mp4 ที่มีอยู่) ; Mac หลับ = รันหลังตื่น
- คลิปที่ต่อไม่สำเร็จ watch ไม่ลองซ้ำ (เตือนครั้งเดียว) ; รอบ 19:35 ลองใหม่ หรือเซฟคลิปใหม่ด้วยชื่ออื่น
- รอบ 19:35 (`auto-prepare --gen`): ต่อ final.mp4 แล้วย้าย 1-todo -> 2-ready ; Reel ขึ้น FB แล้ว (ย้อนหลัง 14 วัน) -> _done
- เจอคลิปใน flow/ หรือ meta/ (หรือ root ของ pack) -> ต่อเป็น `final.mp4` ข้างคลิป: Start 2 วิ + คลิป + End 2 วิ, 1080x1920, เก็บเสียงคลิป, ไม่แก้ต้นฉบับ (`scripts/reel_final.py`, ต้องมี `ffmpeg`)
- มี final แล้ว = ไม่ต่อซ้ำ (อยากต่อใหม่ให้ลบ final.mp4) ; ต่อไม่สำเร็จ = อยู่ 1-todo + แจ้งเหตุผล
- `meta/voice.txt` มีเมื่อ STP OK คำ 4 บรรทัดแล้ว (`words-ok.json`)
- โฟลเดอร์แบบเก่าที่ root: `pipeline.py drive-sync --migrate` (list อย่างเดียว) แล้วค่อย `--migrate --apply`

ตั้งค่าครั้งเดียวบน Mac:
1. `brew install rclone`
2. `rclone config` -> n -> ชื่อ `gdrive` -> Storage `drive` -> scope `3` (drive.file) หรือ `1` -> เปิด browser login
3. (ตัวเลือก) `.env`: `DRIVE_REMOTE=gdrive`, `DRIVE_FOLDER=stp-picks-flow`
4. `python3 scripts/pipeline.py drive-sync --check`

ใช้งาน: `pipeline.py drive-sync --package <dir>` | `--all-pending [--days 7]` | `--dry-run`
rclone config อยู่ใน ~/.config/rclone ไม่เข้า git
