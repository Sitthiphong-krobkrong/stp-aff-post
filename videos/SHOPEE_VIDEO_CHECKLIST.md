# Shopee Video upload checklist (คลิป 10s เดียวกับ FB Reels)

ใช้คลิปที่ gen เอง (Google Flow) ลงได้ทั้ง FB Reels และ Shopee Video — งานของเราเอง ไม่ติดลิขสิทธิ์

1. [ ] คลิปผ่าน `video_ingest.py ingest <pack>` แล้ว (`<pack>/video.mp4`, 9:16, 10-15s)
2. [ ] เปิดแอป Shopee > Me > Shopee Video (หรือ Creator Center) > อัปโหลด `video.mp4`
3. [ ] **ติดสินค้า** (tag product) ตัวเดียวกับ pack ในแอป — ตรวจชื่อ/ราคาให้ตรงกับ listing
4. [ ] caption สั้น 1-2 บรรทัด + hashtag; ไม่ต้องใส่ลิงก์ (Shopee Video ไม่ใช้ Sub ID)
5. [ ] ใส่ป้าย AI-generated ถ้าแอปมีตัวเลือก
6. [ ] ลงเวลาใกล้ FB Reels 22:00 (ไม่บังคับ)

## ยอดขาย

- Shopee Video: ยอดนับในระบบ Shopee เอง (affiliate dashboard) **ไม่มี Sub ID** -> ไม่อยู่ใน Conversion Report ที่ attribute ด้วย Sub ID
  และไม่อยู่ในตาราง `2b` ของ weekly report; ดูใน Shopee เอง
- FB Reels: ใช้ลิงก์ Sub ID ลงท้าย `-V` (`STPPicks-<Type>-<item_id>-FB<date>-V`) -> Conversion Report แยกเป็นยอดจาก Reels
- ลิงก์ -V สร้างพร้อม A/B ใน snippet รอบ weekly (`offer_snippet.py --week`) เฉพาะสินค้าที่ `video-pick` เลือก
