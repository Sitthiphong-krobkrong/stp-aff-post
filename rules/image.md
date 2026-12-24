# Image brief + generation

**สไตล์: Authentic Commercial UGC** — ภาพมือถือธรรมชาติ สินค้าเด่น ฉากบ้านสะอาด
ไม่จงใจทำภาพสั่น เบลอ รก หรือสกปรก ไม่ใช้ studio/โฆษณาที่จัดเกินจริง

## ฉาก

ฉากต้องเป็นที่เดียวกันทั้ง 4 รูป: gen รูป 1 ก่อน แล้วรูป 2-4 แก้จากรูป 1 (edit-from-1, ดู Layout ba-v1 ด้านล่าง) ไม่ใช้ room plate;
locked attributes/never list ของห้องอยู่ที่ `config/room_plates.json` (mapping `product_type -> room` ที่เดียว) ห้ามบรรยายห้องซ้ำใน brief.json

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
- **ฉากต้องเป็นที่เดียวกันทั้ง 4 รูป (STP 2026-12-11):** องค์ประกอบห้องมาจาก room library แล้ว — `scene` เขียนแค่ตำแหน่งสินค้า (zone); ห้ามเขียน shot ใดให้เพิ่มของที่ shot อื่นไม่มี (เช่น กระจก ประตู หน้าต่างต่างแบบ); ก่อนส่งรูปให้ STP เทียบทั้ง 4 ใบว่าฉากเหมือนกันทุกใบ
- **Checklist ก่อนส่งรูปให้ STP (บังคับ):** รัน `python3 scripts/pre_qa.py --package <dir>` ก่อน (flag = gen ใหม่หรือดูด้วยตา; จับฉากหลุดหนักได้ ~60% สีเพี้ยนเล็กน้อยไม่ถูกจับ) แล้วเปิดรูปทั้ง 4 ใบพร้อมกัน (combined-preview) แล้วเทียบทีละข้อ:
  1) สี/ชนิดของเฟอร์นิเจอร์ (โซฟา โต๊ะ ฯลฯ) 2) หน้าต่าง/ประตู/ผ้าม่าน 3) ของประกอบฉาก (ต้นไม้ กระจก) 4) สัดส่วนสินค้าเทียบกัน (ด้าม ผ้า ถัง)
  5) การวางของสำรอง (กอง/กระจาย) — ใบไหนไม่ตรงให้ gen ใหม่ก่อนส่ง และบอก STP ผลเทียบเป็นข้อๆ
  เมื่อ STP ชี้ปัญหาในรูปหนึ่ง ให้ตรวจ **ทุกใบ** ในแอตทริบิวต์เดียวกัน แล้วแก้ทุกใบที่ผิดในรอบเดียว (ไม่แก้เฉพาะใบที่ถูกชี้)
  ถ้าใบไหนไม่จำเป็นต้องเห็นเฟอร์นิเจอร์ (เช่น close-up) ให้เขียน brief ให้ไม่มีมันในเฟรม แทนการหวังให้สีตรง
- ใช้ reference เพื่อรูปร่าง/สี/วัสดุเท่านั้น ห้ามคัดลอกฉากหรือ composition; ห้ามใช้รูป original โดยตรง (ลิขสิทธิ์ร้านค้า)

## Generation (Codex)

- gen แบบ manual: ถ้าไม่มี `image-generation.md` ให้หยุดและแจ้ง STP; Codex ห้ามเขียน brief เอง
- call ที่ gen_images.py ส่งมา (มี `OUTPUT:` + `PROMPT:` อยู่แล้ว) = gen ทันที ไม่ต้องอ่านไฟล์ brief/rules และไม่รัน pipeline status/queue (prompt render มาจาก image-generation.md แล้ว; ตรวจ brief ที่ฝั่ง gen_images ก่อนเรียก)
- gen_images --run: codex ปฏิเสธเหตุผลเดียวกันครบ 2 ครั้ง (`MAX_REFUSALS`) = หยุดทั้ง run ไม่ retry; ทุกครั้งที่ล้ม log ข้อความสุดท้ายของ codex + stderr tail (ตัด link/token) ลง stderr และ `reason` ใน gen-log
- Headless: `python3 scripts/gen_images.py --handoff <handoff.json> --run [--resume]` (`codex exec` ทีละ pack)
- ส่ง final prompt ใน `image-generation.md` เข้า image_gen **ตามตัวอักษร** แนบ `ref-512.webp` ทุก call
- ข้อยกเว้นเดียว: gen_images ต่อท้าย prompt ของแต่ละรูปด้วยคำ callout ของรูปนั้นจาก `words-ok.json` เป็นความหมายที่ภาพต้องสื่อ และสั่งห้ามเขียนตัวหนังสือ (ทุก layout; ดูได้จาก `gen_images.py --handoff <json> --json`)
- ลำดับ: 01-hero ก่อน 1 call → 02/03/04 parallel ใน 1 ชุด; ไม่ส่ง hero เป็น reference
- ชื่อไฟล์ canonical: `01-hero.png`, `02-close-up.png`, `03-wide-angle.png`, `04-context.png` ใน `generated/`
- **REGEN:** ย้ายไฟล์เดิมเข้า `generated/archive/` เพิ่ม suffix `_v1`, `_v2` ก่อน overwrite
- บันทึก provenance log ท้าย `image-generation.md`

## เว้นที่ให้ callout (ทุก layout)
ทุกรูปต้องมีพื้นที่ว่างข้างสินค้าพอสำหรับข้อความ 2 บรรทัด + ลูกศร สินค้าห้ามเต็มเฟรม (ที่คว่ำจานรูป 2 ข้อความทับสินค้าเพราะเหตุนี้) เขียนใน shots ให้สินค้าเล็กลงและเว้นฝั่งหนึ่งโล่ง ป้องกันตอน gen ถูกกว่าแก้ทีหลัง

## Layout ba-v1 (brief v2, ใช้เมื่อ product.json/post.json มี `layout: ba-v1`; ไม่มี = legacy กฎด้านบน)

- (pack ใหม่, `gen_mode: "edit-from-1"`, template BA_EDIT1_TEMPLATE) gen 1-problem ครั้งเดียว (ไม่แนบ ref/plate, เลิกใช้ room plate) แล้ว edit 2-product / 3-in-use / 4-result จากใบ 1 ขนานกัน (แนบใบ 1 + ref-512); brief: `shots.problem`, `used_for` (สินค้าใช้ทำอะไร), `changes.product/in_use/result` (เฉพาะสิ่งที่เปลี่ยนจากใบ 1), `size_lock.relation` + `size_lock.hand_scale` เป็นความสัมพันธ์ในภาพ (เช่น "พอดีกรอบหน้าต่าง", "มือกว้างเท่า 3 ใบมู่ลี่") ห้ามใช้ cm; codex exec ปิด stdin, timeout 150 วิ, ค้างครบ 2 ครั้งหยุด gen
- brief.json: `shots.problem/product/in_use/result`, `edit_base` (`in_use` หรือ `product`), `changes.problem` / `changes.result` (เฉพาะสิ่งที่เปลี่ยนจากรูปฐาน)
- `render-brief` ทำ prompt 2 ชนิด: gen-from-ref (2-product, 3-in-use) และ edit-from-image (1-problem, 4-result); ค่าตายตัวอยู่ที่ `scripts/brief.py`
- gen 2 wave: wave 1 (2-product + 3-in-use) ก่อน; wave 2 (1-problem + 4-result) แก้จากรูปฐานของ wave 1 timeout ต่อรูป `EDIT_TIMEOUT_S` (default 150) ; ไม่มีรูปฐาน = ข้าม wave 2
- in_use ต้องมีมือ/แขน; ห้ามบังคับขนาดเป็น %; รูปอยู่ที่ `images/`


## ภาพให้ดูเหมือนถ่ายจริง (จากชุดที่แขวนหลังประตู 27 ธ.ค.)
- ดูรูปรีวิวผู้ซื้อ + ขนาดจริงจาก listing ก่อน (ใช้เป็น ref เท่านั้น ห้ามโพสต์/เข้า repo)
- gen รูปผลลัพธ์ (ใบ 4) ทั้งใบครั้งเดียว แล้วทำใบ 3, 2, 1 โดย edit จากใบนั้นใบละครั้ง ห้ามแก้ต่อทอด (ลายผ้าเพี้ยน + ขอบสว่าง)
- มุมมือถือเฉียงเล็กน้อย (ไม่มองตรง), แสงหน้าต่างครึ้ม, ห้องธรรมดา, มีเงาจุดสัมผัส
- `scripts/brief.py` ยังเรียง gen ใบ 1 ก่อน; วิธีนี้ทำ manual ผ่าน codex exec

## ba-v1 size lock (เพิ่ม 21 ธ.ค.)
- brief.json ต้องมี `size_lock.product` (ขนาดจริงจาก listing) + `size_lock.anchor` (ของอ้างอิงในฉาก + ขนาดจริง) มีหน่วย cm/mm/m; validate-brief บังคับ
- render-brief ใส่ SIZE LOCK ใน prompt ทุกใบ (กล้องสูง/ระยะ/เลนส์เดียวกัน); pre_qa เทียบกรอบวงนอกใบ 1 vs 4 (`scene_drift` = regen ใบ 4, `scene_drift_warn` = ตาดูสัดส่วนเป็นพิเศษ)
- brief.json เติม `action_direction` (ทิศ action ทางเดียว) ถ้าจะทำ Reel
- hook (pack ใหม่ edit-from-1, `brief.json hook` ภาษาไทย): เลือกคู่กับ `used_for` ก่อน gen ตาม `rules/hook-callout-guide.md` (pattern A สถานการณ์จริง เป็นค่าเริ่มต้น / B อยากได้ X แต่ Y); ใบ 1 ใช้ฉากของ hook; hook เดียวกันต้องใช้เป็น caption บรรทัดแรก, callout ใบ 1, Reel 1.5 วิแรก; ห้ามระบุราคาเป๊ะ (ใช้ "หลักร้อย"); validate_brief บังคับ
