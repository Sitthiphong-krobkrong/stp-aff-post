# Drive sync (รูปไว้ทำ Reel จากมือถือ)

หลัง auto_gen (19:35) QA ผ่าน -> อัปรูป `generated/` 4 ใบ (ไม่มีตัวหนังสือ) ขึ้น Google Drive
`<DRIVE_FOLDER>/<pack>/01-hero.png ... 04-context.png + prompt.txt (Flow prompt) + reel-caption.txt (FB Reels แบบสั้น + ลิงก์ -V) + shopee-caption.txt (Shopee Video: CAPTION/SEARCH/LINK ไม่มี Sub ID)` แล้ว ntfy. ล้มก็ไม่บล็อก pipeline (แค่ ntfy เตือน)

ตั้งค่าครั้งเดียวบน Mac:
1. `brew install rclone`
2. `rclone config` -> n -> ชื่อ `gdrive` -> Storage `drive` -> scope `3` (drive.file) หรือ `1` -> เปิด browser login
3. (ตัวเลือก) `.env`: `DRIVE_REMOTE=gdrive`, `DRIVE_FOLDER=stp-picks-flow`
4. `python3 scripts/pipeline.py drive-sync --check`

ใช้งาน: `pipeline.py drive-sync --package <dir>` | `--all-pending [--days 7]` | `--dry-run`
rclone config อยู่ใน ~/.config/rclone ไม่เข้า git
