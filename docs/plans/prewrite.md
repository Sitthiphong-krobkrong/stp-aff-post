# Prewrite — เขียน caption + brief ล่วงหน้าบน cloud

เป้า: Mac เหลือแค่ gen รูป + QA (ไม่ต้องรอ AI เขียน caption/brief ทุก batch)

```
Mac  auto-prepare (19:35)      -> pack มี ref-512 + product.json (ยังไม่มี caption/brief)
Mac  pipeline.py prewrite export [--out DIR]   -> DIR/<pack>/request.json + ref.jpg
     ส่ง DIR ให้ cloud (git branch หรือ project files)
Cloud AI อ่าน request.json + ref.jpg + rules -> เขียน DIR/<pack>/result.json
     (caption A/B ตาม rules/caption-hooks.md, brief ตาม skill stp-image-brief + zones ของ room)
Mac  pipeline.py prewrite apply --bundle DIR   -> lint-caption + validate-brief + render-brief
```

- result.json: `{item_id, captions:{A,B}, brief:{...}, notes}`; บรรทัดสุดท้ายของ caption = `พิกัดสินค้า: {LINK}`
  apply แทนด้วย affiliate_link ของ pack และเลือก A/B ตาม `ab_variant`; อีกแบบเก็บ `caption.<A|B>.txt`
- ตรวจ: item_id ตรง pack, lint เดิมทั้งสองแบบ, hook A/B ต้องต่างกัน+ต่าง type, hook ไม่ซ้ำข้าม pack, validate_brief
- ไม่ทับ caption.txt/brief.json ที่มีแล้ว (ยกเว้น --force); บันทึก `prewrite.json` ใน pack
- ไม่แตะ link/Sub ID/offer; ถ้า link เปลี่ยนทีหลัง `lint-caption --sync` แก้บรรทัดพิกัดให้
- `prewrite status` ดู pack ใน bundle ที่ยังไม่มี result
