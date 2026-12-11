# Image brief + generation

**สไตล์: Authentic Commercial UGC** — ภาพมือถือธรรมชาติ สินค้าเด่น ฉากบ้านสะอาด
ไม่จงใจทำภาพสั่น เบลอ รก หรือสกปรก ไม่ใช้ studio/โฆษณาที่จัดเกินจริง

## Brief (Claude)

- เปิดดู `original/ref-512.webp` ก่อน แล้ว **เติมเฉพาะ `brief.json`** (prepare สร้างโครงไว้ให้):
  `product`, `scene`, `grounding`, `is_electric` (+ `cord_exit`, `cord_route`), `storage_after_state`,
  `shots.hero / close_up / wide_angle / context` — ภาษาอังกฤษ สั้น เฉพาะสิ่งที่ต่างกันต่อสินค้า
- รัน `python3 scripts/pipeline.py render-brief --package <dir>` → ได้ `image-generation.md` พร้อม final prompt 4 shot
- **block ตายตัว (camera, negative, shot keyword, power cord, after-state) อยู่ใน `scripts/brief.py`**
  ห้ามพิมพ์ซ้ำใน brief.json; ถ้าจะเปลี่ยน global rule ให้แก้ที่ `scripts/brief.py` ที่เดียว
- ห้ามบังคับขนาดเป็น % (render จะ reject)

**บทบาทแต่ละ shot (บังคับทุก product):**

| Shot | ตอบคำถาม | หลักสำคัญ |
|---|---|---|
| `01-hero` | น่าซื้อไหม — ได้อะไร | medium shot สินค้าเต็มตัว พร้อมใช้งาน ไม่ empty showroom; สินค้าเก็บของใส่ `storage_after_state` (ของ 2–4 ชิ้นตาม use case จริง) |
| `02-close-up` | ทำมาดีไหม | กล้องใกล้กว่า hero อย่างชัดเจน โฟกัสวัสดุ/โลโก้/กลไก |
| `03-wide-angle` | ใหญ่แค่ไหน | กล้องไกลกว่า hero เห็นฉากรอบข้างเพื่อประเมิน scale |
| `04-context` | ใช้ยังไงในชีวิตจริง | hand/arm only (default); ห้ามโชว์ใบหน้า; ต้องมี action จริง ตรงกับ use case |

- **สินค้าไฟฟ้า (มีสายปลั๊ก):** `is_electric: true` → render ใส่สายไฟทุก shot ให้เอง
- **สินค้าทำความสะอาด:** ห้องน้ำได้รับการดูแล กระเบื้อง/ยาแนวสะอาด พื้นแห้ง ห้ามมีคราบรา คราบหนัก ขยะ;
  ให้ตัวสินค้าเด่น ไม่สื่อประสิทธิภาพเกินหลักฐาน
- **ฉากต้องเป็นที่เดียวกันทั้ง 4 รูป (STP 2026-12-11):** `scene` ต้องระบุองค์ประกอบคงที่ชัดเจน (หน้าต่าง 1 บาน ตำแหน่ง/กรอบ, ของประกอบฉาก, แสง) และใส่ "no mirror/no door/no other fixtures" ถ้ามี; ห้ามเขียน shot ใดให้เพิ่มของที่ shot อื่นไม่มี (เช่น กระจก ประตู หน้าต่างต่างแบบ); ก่อนส่งรูปให้ STP เทียบทั้ง 4 ใบว่าฉากเหมือนกันทุกใบ
- **Checklist ก่อนส่งรูปให้ STP (บังคับ):** เปิดรูปทั้ง 4 ใบพร้อมกัน (combined-preview) แล้วเทียบทีละข้อ:
  1) สี/ชนิดของเฟอร์นิเจอร์ (โซฟา โต๊ะ ฯลฯ) 2) หน้าต่าง/ประตู/ผ้าม่าน 3) ของประกอบฉาก (ต้นไม้ กระจก) 4) สัดส่วนสินค้าเทียบกัน (ด้าม ผ้า ถัง)
  5) การวางของสำรอง (กอง/กระจาย) — ใบไหนไม่ตรงให้ gen ใหม่ก่อนส่ง และบอก STP ผลเทียบเป็นข้อๆ
  เมื่อ STP ชี้ปัญหาในรูปหนึ่ง ให้ตรวจ **ทุกใบ** ในแอตทริบิวต์เดียวกัน แล้วแก้ทุกใบที่ผิดในรอบเดียว (ไม่แก้เฉพาะใบที่ถูกชี้)
  ถ้าใบไหนไม่จำเป็นต้องเห็นเฟอร์นิเจอร์ (เช่น close-up) ให้เขียน brief ให้ไม่มีมันในเฟรม แทนการหวังให้สีตรง
- ใช้ reference เพื่อรูปร่าง/สี/วัสดุเท่านั้น ห้ามคัดลอกฉากหรือ composition; ห้ามใช้รูป original โดยตรง (ลิขสิทธิ์ร้านค้า)

## Generation (Codex)

- ถ้าไม่มี `image-generation.md` ให้หยุดและแจ้ง STP; Codex ห้ามเขียน brief เอง
- Headless: `python3 scripts/gen_images.py --handoff <handoff.json> --run [--resume]` (`codex exec` ทีละ pack)
- ส่ง final prompt ใน `image-generation.md` เข้า image_gen **ตามตัวอักษร** แนบ `ref-512.webp` ทุก call
- ลำดับ: 01-hero ก่อน 1 call → 02/03/04 parallel ใน 1 ชุด; ไม่ส่ง hero เป็น reference
- ชื่อไฟล์ canonical: `01-hero.png`, `02-close-up.png`, `03-wide-angle.png`, `04-context.png` ใน `generated/`
- **REGEN:** ย้ายไฟล์เดิมเข้า `generated/archive/` เพิ่ม suffix `_v1`, `_v2` ก่อน overwrite
- บันทึก provenance log ท้าย `image-generation.md`
