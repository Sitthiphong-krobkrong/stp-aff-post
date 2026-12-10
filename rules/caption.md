# Caption

- เปิดดู `original/ref-512.webp` จริงก่อนเสมอ — ห้ามอิงจากชื่อหรือ search result
- อ่าน `.claude/skills/stp-affiliate-caption/SKILL.md` ก่อนเขียน (เนื้อหา, angle, tone)
- Angle: Problem–Solution / Lifestyle / Feature–Benefit / Convenience ตาม skill
- Quality gate: score ≥ 8.0 ถึงจะ READY; ต่ำกว่า 8.0 ต้องแก้ก่อน save
- **Format ไม่ต้องตรวจเอง:** เขียน `caption.txt` แล้วรัน
  `python3 scripts/pipeline.py lint-caption --package <dir> --sync`
  lint ตรวจ CTA บรรทัดสุดท้าย `พิกัดสินค้า: <URL>`, hashtag (จำนวน + #STPPicks/#ShopeeAffiliate บรรทัดเดียวก่อน CTA),
  banned phrase, emoji, bullet, style label — ค่าทั้งหมดอยู่ที่ `scripts/caption_lint.py`
  `--sync` แก้บรรทัดพิกัดให้ตรง link ล่าสุด และเขียน caption เข้า `post.json` เมื่อผ่าน
- แก้เฉพาะ error ที่ lint แจ้ง ไม่ต้องเขียนใหม่ทั้งหมด
