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
- รอบ 19:35 (`auto-prepare --gen`): มีคลิปใน 1-todo -> 2-ready ; Reel ขึ้น FB แล้ว (ย้อนหลัง 14 วัน) -> _done
- คลิปใน flow/ หรือ meta/ (หรือ root ของ pack) อย่างใดอย่างหนึ่ง = พร้อมโพสต์
- `meta/voice.txt` มีเมื่อ STP OK คำ 4 บรรทัดแล้ว (`words-ok.json`)
- โฟลเดอร์แบบเก่าที่ root: `pipeline.py drive-sync --migrate` (list อย่างเดียว) แล้วค่อย `--migrate --apply`

ตั้งค่าครั้งเดียวบน Mac:
1. `brew install rclone`
2. `rclone config` -> n -> ชื่อ `gdrive` -> Storage `drive` -> scope `3` (drive.file) หรือ `1` -> เปิด browser login
3. (ตัวเลือก) `.env`: `DRIVE_REMOTE=gdrive`, `DRIVE_FOLDER=stp-picks-flow`
4. `python3 scripts/pipeline.py drive-sync --check`

ใช้งาน: `pipeline.py drive-sync --package <dir>` | `--all-pending [--days 7]` | `--dry-run`
rclone config อยู่ใน ~/.config/rclone ไม่เข้า git
