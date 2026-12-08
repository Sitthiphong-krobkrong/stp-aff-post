# Shared Agent Memory — STP Picks

ไฟล์นี้ใช้ร่วมกันระหว่าง Claude Code และ Codex
**อ่านทุกครั้งที่เริ่ม session** และ**อัปเดตเมื่อเรียนรู้สิ่งใหม่**

---

## Workflow

- STP ขอเพิ่ม Link QA Agent หลังปัญหาลิงก์วันที่ 5 ธ.ค. 2026 และสั่งให้ลง handoff ก่อน; ยังไม่ได้ implement. ดู `HANDOFF.md` สำหรับบทบาท, gate, หลักฐาน และกรณีทดสอบที่ต้องทำ; ยังไม่ทราบอาการ/URL ของเหตุการณ์จริง จึงอย่าระบุ root cause โดยเดา
- โพสต์วันละ 3 รอบ: 07:00, 12:00, 18:00 (`Asia/Bangkok`) — 1 สินค้าต่อรอบ
- ทุก caption ต้องมี hashtag ที่ Agent คิดจากข้อมูลสินค้าจริง **3 แท็กพอดี** ใน `caption.txt` และ `post.json`; วางก่อน `พิกัด: <link>` ซึ่งเป็นบรรทัดสุดท้าย และไม่ใช้แท็กที่อ้าง claim โดยไม่มีหลักฐาน
- Seagull วันที่ 5 ธ.ค. 2026: STP ส่งภาพหน้าจอ Facebook ที่เห็นโพสต์ใช้ `#เครื่องใช้ในครัว #ของใช้ในบ้าน #แม่บ้านรีวิว`; local `caption.txt` และ `post.json` เดิมไม่มีแท็ก จึงเติมให้ตรงกับภาพหน้าจอแล้ว. ภาพหน้าจอไม่ยืนยัน Facebook post ID, เวลาเผยแพร่จริง หรือภาพครบทั้ง 4 ใบ; ดู `output/.handoff/handoff-2026-12-05-seagull-images-and-hashtags.md`
- ทุกวันต้องมี package ครบ 3 รอบพร้อมก่อนถึงวันโพสต์; ถ้าไม่ครบให้ flag STP ทันที
- โฟลเดอร์ `research/candidates/YYYY-MM-dd/` ใช้ **วันโพสต์เป้าหมาย** ตามเวลาไทย; วันที่เริ่มค้นเก็บใน metadata (`research_started_at`)

## Image generation

- รูปแบบ overlay ปัจจุบันตาม `AGENTS.md`, `CLAUDE.md` และ `scripts/overlay.py`: callout 1 ตัวต่อรูป ใช้ `text`, `x`, `y`; ตัวอักษรสีเข้มบนพื้นขาวกึ่งโปร่งใสมุมมน (pill) ไม่มีเส้นหรือลูกศร. ก่อนหน้านี้มีข้อกำหนด text-only ที่ขัดกับโค้ดปัจจุบัน; ภาพใหม่ต้องกันพื้นที่สำหรับ overlay โดยไม่สร้างตัวอักษรลงภาพ
- ใช้ **Codex `image_gen`** สำหรับภาพหลัก 4 UGC เท่านั้น — **ห้ามสร้าง `combined-preview-with-callouts.png` โดยเด็ดขาด** (เปลือง token image_gen, ไม่ได้โพสต์, เลิกใช้แล้ว)
- Claude Code ใช้ ChatGPT web ผ่าน Chrome MCP ได้เฉพาะเมื่อทำเบื้องหลังโดยไม่เปิดหรือสลับจอ; Codex `image_gen` ไม่ต้องเปิดหน้าเว็บ
- `combined-preview.png` (grid เปล่า สำหรับ QA อย่างเดียว) ใช้ `scripts/combined_preview.py` — ไม่โพสต์ Facebook
- ถ้าดาวน์โหลดรูปจาก ChatGPT web: ใช้ **canvas trick** ตรงๆ อย่าลองวิธีอื่นก่อน (เปลือง token)
- มาตรฐานภาพคือ **Authentic Commercial UGC**: ภาพมือถือที่เป็นธรรมชาติ สินค้าเด่น ฉากบ้านสะอาดสมเหตุสมผล แสงและ Perspective น่าเชื่อ; ไม่จงใจเพิ่มความรก คราบ ภาพสั่น เบลอ หรือองค์ประกอบที่แย่งความสนใจ และไม่ใช้ studio/โฆษณาที่จัดเกินจริง. รักษาโลโก้และรายละเอียดจริงจาก listing; ห้ามเพิ่มโลโก้หรือข้อความโฆษณา
- STP ชอบภาพทดลอง SY coffee table ที่ให้สินค้าเด่นชัดแม้ยังเป็น UGC (`output/research/02-candidates/2026-12-12/58151301003-sy-coffee-table/generated/03-wide-angle-product-focus-trial.png`). ทุกภาพต้องให้สินค้าหรือรายละเอียดที่ตั้งใจสื่อเป็นจุดสนใจหลัก ฉากมีไว้บอกบริบท; ใช้จุดสังเกตห้อง แสง และของประกอบหลักร่วมกันทั้ง 4 ภาพ หลีกเลี่ยงเปอร์เซ็นต์ขนาดตายตัวที่ทำให้สัดส่วนผิดจริง. ภาพทดลองยังไม่แทนภาพ canonical เพราะฉากไม่ตรงอัลบั้มเดิม
- ภาพสินค้าทำความสะอาดต้องเป็นฉากบ้านจริงที่สะอาดและน่าใช้ (ห้องน้ำ กระเบื้อง ยาแนว อ่างได้รับการดูแล พื้นแห้ง); เลี่ยงคราบรา คราบหนัก ขยะ และความเลอะที่ดูไม่ถูกสุขอนามัย; ไม่สื่อประสิทธิภาพเกินหลักฐาน

## QA gates

- Agent ต้องตรวจ affiliate link destination เองก่อน ready-to-post ทุกครั้ง — ห้ามปล่อยให้ STP ตรวจ
- บันทึกผลตรวจลง `product.json` (`affiliate_link_destination_check`)
- **Minimum commission gate:** ค่าคอมโดยประมาณต่อออเดอร์ (`ราคา × อัตราค่าคอมช่องทางโซเชียล`) ต้อง ≥ **฿20** — archive candidate ที่ไม่ผ่านพร้อมระบุ `commission_below_threshold`; STP override ได้ในกรณีพิเศษ
- หน้า Shopee Affiliate แสดง `% ลด` ก่อนชื่อสินค้าและ `อัตราค่าคอมมิชชัน` แยกกัน; ห้ามนำส่วนลดมาคำนวณค่าคอม. ตรวจพบข้อมูล candidate วันที่ 5–7 ธ.ค. 2026 ที่เคยบันทึกส่วนลดเป็นค่าคอม จึงลบ estimate เดิมและให้ยืนยันค่าคอมจริงก่อนใช้
- `qa-pending` ต้องนับเป็นสินค้าใช้งานแล้วใน `pipeline.py` dedup ทั้ง item ID และชนิดสินค้า; status CLI ต้องแสดง package ที่รอ QA เพื่อไม่เข้าใจผิดว่าเป็น candidate ใหม่
- Handoff วันที่ 7 ธ.ค. 2026: RAMAX, Carlino และ CIVAGO สร้างภาพ UGC ครบแล้วแต่ยังอยู่ `03-qa-pending` เพราะราคา/ค่าคอมของตัวเลือกและยอดขายยังยืนยันไม่ครบใน background Affiliate session; ดู `output/.handoff/handoff-2026-12-07.json` สำหรับ checks รายสินค้า. ค่าคอมจากราคา offer ที่บันทึกไว้เมื่อคิดเฉพาะอัตราโซเชียลคือ ฿43.68, ฿31.80, ฿66.40 ตามลำดับ; Sub ID ของ RAMAX และ CIVAGO ใน candidate เดิมสะกดไม่ตรงกับ redirect และแก้ใน package แล้ว. การลองซ้ำพบว่า browser access host ใช้ไม่ได้, Chrome ที่เปิดไม่มี remote debugging และ isolated profile `Your Chromium` ถูก Shopee ส่งไป `verify/traffic/error`; DB ไม่มีแถวของ 3 item ID นี้

## Token efficiency

- T09 deterministic offline QA/assembly is `scripts/qa_assemble.py`; report and CLI examples are in `reports/T09_QA_ASSEMBLY_REPORT.md`. It only writes isolated `output/research/image-tests/` packages with `publish_allowed=false`; the T01-A full-image fixture is local/ignored, and visual plus live commercial checks remain pending after deterministic pass
- T01-A offline baseline (Kades item 41208544581) อยู่ใน `reports/T01_BASELINE_REPORT.md` และ `reports/evidence/T01-A/`: จับ counter ระดับ Codex session แบบ start/end ต่อ stage ได้แล้ว; test package อยู่ใต้ ignored `output/research/image-tests/T01-A-2026-12-05-kades/` และ `publish_allowed=false`. ภาพ 4 calls, image token usage ไม่มี telemetry; T01-B live offer/commission/link ยัง pending จึงห้ามใช้ test package เป็น production
- **STP ไม่ต้องการให้หน้าเว็บเปิดหรือเด้งบนจอ:** ทั้ง Codex และ Claude ใช้ CLI, API ที่ได้รับอนุญาต หรือ browser แบบ headless/background เท่านั้น; ห้ามสลับหน้าต่าง/แท็บ Chrome ของ STP เอง หาก session Affiliate ใช้เบื้องหลังไม่ได้ ให้บันทึก blocked/QA pending และสิ่งที่ขาด ห้าม fallback เป็น browser ที่มองเห็น เว้นแต่ STP สั่งเปิดจอครั้งนั้นชัดเจน
- เริ่ม `python3 scripts/pipeline.py status` และ DB/`output/research/` ก่อนเสมอ; ใช้ browser เบื้องหลังเฉพาะเมื่อต้องตรวจ offer/listing สด สร้าง Affiliate link/Sub ID หรือตรวจ redirect และตรวจโปรไฟล์พร้อมแท็บ/URL โดยไม่เปลี่ยนหน้าจอก่อนใช้
- หลีกเลี่ยง screenshot ที่ไม่จำเป็น

## Agent coordination

- เมื่อเพิ่มหรือแก้ rule ใดๆ ต้องอัปเดต **ทั้ง AGENTS.md + CLAUDE.md + MEMORY.md** พร้อมกันเสมอ
