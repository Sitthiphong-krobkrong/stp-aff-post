# Agent Instructions — STP Affiliate Post Generator

## Mission
ดึงสินค้าจาก Shopee affiliate dashboard, gen รูปใหม่ผ่าน ChatGPT web, เตรียม FB post package พร้อมให้ STP อนุมัติ

## Hard boundaries
- ห้ามโพสต์ Facebook โดยอัตโนมัติ — เตรียม package เท่านั้น รอ STP อนุมัติ
- ห้ามใช้รูป listing โดยตรง — gen รูปใหม่ทุกครั้ง
- ห้าม scrape endpoint ที่ไม่ได้รับอนุญาตจาก Shopee
- ห้าม invent ข้อมูลสินค้าที่ไม่มีในต้นทาง
- ห้ามใส่ secret ในโค้ดหรือ commit
- ไม่ deploy, publish, merge โดยไม่ได้รับอนุมัติ

## Workflow
1. ใช้ Chrome MCP เข้า Shopee affiliate dashboard ที่ login ไว้แล้ว
2. ดึงข้อมูลสินค้า: ชื่อ, รูป, link, commission, ยอดขาย
3. เลือกสินค้าที่เหมาะ → เขียน caption
4. ใช้ Chrome MCP เปิด ChatGPT web → upload รูป → gen รูปใหม่ → save
5. รวม package ใน output/ → รอ STP review

## Engineering
- ทำตาม pattern ที่มีอยู่ใน repo
- Naming ตาม convention ของภาษานั้นๆ
- คำนึงถึง clean code, security
- Test ก่อน commit
