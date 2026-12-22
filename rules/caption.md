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
- Hook (บรรทัดแรก): อ่าน `rules/caption-hooks.md` (template 8 แบบ + สิ่งที่ห้าม)
- แก้เฉพาะ error ที่ lint แจ้ง ไม่ต้องเขียนใหม่ทั้งหมด

## A/B variant (caption hook)
- `prepare` ใส่ `ab_variant` ลง product.json (วันเดียวกันมี A และ B อย่างละตัว สลับตำแหน่ง 12:00/21:00 รายวัน; เก็บใน data/ab_state.json)
- A/B ทีละตัวแปร: เขียน hook 2 แบบ (A = เดิม, B = อีกแบบ) แล้วใช้แบบที่ตรงกับ `ab_variant`
- Sub ID field 5 = variant: `offer_snippet.py` ใส่ให้เอง (--pick ใช้ ab_variant ใน product.json; candidate สลับ A/B) และ `browser_link.py --apply` บันทึก variant จาก link ลง product.json + data/ab_state.json — เขียน hook ตาม `ab_variant` หลัง apply link
- ดูผล: `python3 scripts/pipeline.py ab-report`


## caption ของ ba-v1 (ผ่อนสูตรเก่า 22 ธ.ค.)
- lint-caption ตรวจ: emoji=0, ไม่มี bullet, ไม่สั่งให้ดูรูป, ไม่มี ร้านระบุ/ร้านบอก/ร้านว่า, ไม่ระบุราคาเป๊ะ, บรรทัดแรก = hook ใน brief.json, hashtag + พิกัดครบ; ความยาวเนื้อหา 265-315 = เตือนเท่านั้น
- ไม่บังคับ "เลยลอง...ตัวนี้" และ "...เดิม ... แต่ ..." อีกต่อไป (ใช้ได้ถ้าเข้ากับเรื่อง)
- Reel / Shopee Video: ดู rules/hook-callout-guide.md ข้อ 6.5; lint ด้วย `python3 scripts/reel_caption.py lint <pack>`
- เวลาโพสต์: 12:00 / 19:30 / 21:00 (วันละ 2 โพสต์รูป; 19:30 ใช้แทน 21:00)
