---
name: stp-image-gen
description: Run image_gen from the rendered image-generation.md prompts and write targeted correction prompts when visual QA fails.
---

# STP Picks Image Generation
Version: 0.2.0

## Role and boundary
Prompt ปกติ **ไม่ต้องเขียนเอง**: Claude เติม `brief.json` แล้ว `scripts/brief.py` render final prompt 4 shot ไว้ใน `image-generation.md`
skill นี้ใช้แค่ 2 กรณี: (1) รัน gen ตาม prompt ที่ render แล้ว (2) เขียน correction prompt หลัง visual QA ไม่ผ่าน
กฎทั้งหมดอยู่ที่ `rules/image.md`; ห้ามแก้ production asset นอก `generated/`, ห้าม bypass QA, ห้าม publish

## Generate
- Headless (แนะนำ): `python3 scripts/gen_images.py --handoff <handoff.json> --run [--resume]`
  → `codex exec` ทีละ pack, แนบ `original/ref-512.webp`, 01-hero ก่อนแล้ว 02-04 parallel
- Manual: อ่าน prompt จาก `image-generation.md` แล้วส่งเข้า image_gen ตามตัวอักษร แนบ ref-512 ทุก call
- ไม่มี `image-generation.md` → หยุดและแจ้ง STP (ห้ามใช้ prompt default)
- บันทึก provenance log ท้าย `image-generation.md`

## Correct (เมื่อ QA ไม่ผ่าน)
- REGEN เฉพาะ shot ที่ fail: ย้ายไฟล์เดิมเข้า `generated/archive/` เติม `_v1`, `_v2`
- ใช้ `templates/correction-prompt.md`: prompt เดิมจาก `image-generation.md` + แก้เฉพาะจุดที่ QA ระบุ
- อ่าน `references/*` หรือ `cases/*` เฉพาะเมื่อปัญหาตรงหัวข้อนั้น (physical plausibility, scene, reference strategy)
