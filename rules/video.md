# Video production

- **Manual workflow เท่านั้น** — ไม่ต้อง automate; ดูรายละเอียดใน `videos/README.md`
- **Input**: 4 ภาพจาก `annotated/` ตามลำดับ อัปโหลดเข้า Google Flow ด้วยตนเอง
- **Prompt**: ใช้ Universal Master Prompt จาก `videos/UNIVERSAL_VIDEO_PROMPT.md` ทั้งชุด ห้ามแก้
- **Settings**: Aspect Ratio 9:16, single generation, output 1, 10–15s เท่านั้น
- **Publishing**: 21:00 Photo Post, 22:00 Facebook Reels (ยังทดลองอยู่)
- **Credits**: ~12–24 credits/generation; ตรวจก่อน generate; ห้าม regen โดยไม่จำเป็น
- ห้าม implement video automation เว้นแต่ STP สั่งชัดเจน
- **Video candidate — 1 ตัวต่อวัน:** ประเมิน VSS จาก `videos/PRODUCT_SELECTION.md`
  เลือก 1 ตัวที่ Tier สูงสุด; บันทึก `video_suitability_tier` และ `video_recommended: true`
  วาง `video-candidate.md` ใน folder ของสินค้าที่เลือก
  ถ้า Tier ต่ำกว่า B (< 60) ทั้งวัน ให้แจ้ง STP ก่อน
