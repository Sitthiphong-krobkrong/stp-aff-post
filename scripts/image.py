"""
IMAGE — gen รูปใหม่ผ่าน ChatGPT web (DALL-E)
ส่งรูป original เป็น reference → prompt ให้ gen รูปใหม่ที่แสดงสินค้าเดียวกัน
ห้ามใช้รูป original โดยตรง (ลิขสิทธิ์ร้านค้า)
"""

import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.scrape import Product


_IMAGE_ROLES = {
    1: "Hero — เห็นสินค้าทั้งชิ้นชัดเจน ใช้เป็นรูปแรกของอัลบั้ม",
    2: "Close-up — ระยะใกล้ชี้ให้เห็น feature หรือรายละเอียดที่โดดเด่น",
    3: "Wide Angle — มุมกว้างเห็นสินค้าในฉาก/สภาพแวดล้อมจริง",
    4: "Context — ใช้งานจริง หรือภาพที่สื่อ use case ของสินค้า",
}


def build_gen_prompt(product: Product, image_index: int = 1) -> str:
    """สร้าง prompt ภาพ UGC 1 รูปในอัลบั้ม 4 รูป โดยรูปแรกเป็น Hero
    ใช้ข้อมูลจาก product เพื่อให้ prompt specific และลด regeneration
    """
    if image_index not in range(1, 5):
        raise ValueError("image_index ต้องอยู่ระหว่าง 1 ถึง 4")

    name = product.name
    category = product.category or "สินค้า"
    role = _IMAGE_ROLES[image_index]

    prompt = (
        f"I'm attaching a product photo as reference. "
        f"Generate a NEW, original UGC-style image of the same product: \"{name}\" ({category}).\n\n"
        f"This is image {image_index}/4: {role}\n\n"
        f"Requirements:\n"
        f"- Match the reference exactly: same shape, color, material and visible features; invent nothing\n"
        f"- Authentic Commercial UGC: natural smartphone photo in a clean believable home; clear product, plausible scale, perspective, contact and light; no deliberate dirt, clutter, blur or shake\n"
        f"- Same identifiable room scene and lighting across all 4 images for album consistency\n"
        f"- Preserve genuine logos and markings visible on the referenced product; no added logos, watermarks, promotional text or invented details\n"
        f"- Square 1:1 aspect ratio"
    )
    return prompt


def build_chatgpt_instructions(product: Product, original_image_path: str) -> str:
    """สร้างขั้นตอน ChatGPT ที่ไม่เปิดหรือสลับหน้าต่างเว็บบนจอ STP"""
    prompt = build_gen_prompt(product)

    instructions = f"""
=== ChatGPT Image Generation Steps ===

Product: {product.name}
Original image: {original_image_path}

Steps:
1. ใช้ Chrome MCP/ChatGPT web เฉพาะเมื่อเข้าถึงแบบเบื้องหลังได้โดยไม่เปิดหรือสลับหน้าต่าง/แท็บบนจอ STP; หากทำไม่ได้ให้บันทึก blocked และหยุด
2. เริ่ม chat ใหม่ใน session เบื้องหลัง หรือใช้ chat ที่เข้าถึงได้โดยไม่รบกวนหน้าจอ
3. กดปุ่ม attachment (clip icon) แล้ว upload รูป:
   {original_image_path}
4. พิมพ์ prompt:
   ---
   {prompt}
   ---
5. รอให้ ChatGPT gen รูปเสร็จ
6. กด download รูปที่ gen ได้
7. Save ไปที่ candidate folder เดิมใต้ output/research/02-candidates/YYYY-MM-dd/<item-id>-<product>/generated/ โดย YYYY-MM-dd คือวันโพสต์เป้าหมายตามเวลาไทย; ย้ายไป ready-to-post หลังผ่าน QA

Note:
- ตรวจว่ารูปที่ gen ตรงกับสินค้าจริง ไม่บิดเบือน
- ถ้ารูปไม่ดี ให้ขอ gen ใหม่
- ห้ามใช้รูป original โดยตรง
"""
    return instructions


# ---------------------------------------------------------------------------
# Image file management
# ---------------------------------------------------------------------------

def get_output_dir(product: Product) -> Path:
    """คืน candidate ใต้วันที่ค้นข้อมูล โดยใช้ item ID กันซ้ำข้ามวัน"""
    if not product.item_id:
        raise ValueError("ต้องมี item_id ก่อนเก็บรูปใน research/02-candidates เพื่อป้องกัน candidate ซ้ำ")
    slug = product.name[:40].replace(" ", "-").lower()
    output = Path("output")
    candidates = output / "research" / "02-candidates"
    candidate_matches = []
    for bucket in (candidates, output / "ready-to-post", output / "published", output / "research" / "00-archive"):
        if not bucket.exists():
            continue
        for metadata in bucket.rglob("product.json"):
            try:
                existing = json.loads(metadata.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if str(existing.get("item_id", "")) != str(product.item_id):
                continue
            if bucket == candidates:
                candidate_matches.append(metadata.parent)
            else:
                raise FileExistsError(
                    f"Shopee item_id {product.item_id} already exists in {metadata.parent}; "
                    "review or archive the existing record before reusing it"
                )
    if len(candidate_matches) > 1:
        raise FileExistsError(
            f"Multiple research candidates exist for item_id {product.item_id}; "
            "archive duplicate records before continuing"
        )
    if candidate_matches:
        return candidate_matches[0]
    if product.scraped_at:
        observed = datetime.fromisoformat(product.scraped_at)
        if observed.tzinfo is not None:
            observed = observed.astimezone(ZoneInfo("Asia/Bangkok"))
        research_date = observed.date()
    else:
        research_date = datetime.now(ZoneInfo("Asia/Bangkok")).date()
    return candidates / research_date.isoformat() / f"{product.item_id}-{slug}"


def save_generated_image(source_path: Path, product: Product, index: int = 0) -> Path:
    """Copy รูปที่ gen แล้วไปเก็บใน research candidate จนกว่าจะกำหนดรอบโพสต์"""
    output_dir = get_output_dir(product)
    gen_dir = output_dir / "generated"
    gen_dir.mkdir(parents=True, exist_ok=True)

    ext = source_path.suffix or ".png"
    dest = gen_dir / f"gen-{index}{ext}"
    shutil.copy2(source_path, dest)
    return dest


def save_original_reference(source_path: Path, product: Product, index: int = 0) -> Path:
    """Copy รูป original ไปเก็บเป็น reference (ห้ามโพสต์)"""
    output_dir = get_output_dir(product)
    orig_dir = output_dir / "original"
    orig_dir.mkdir(parents=True, exist_ok=True)

    ext = source_path.suffix or ".jpg"
    dest = orig_dir / f"ref-{index}{ext}"
    shutil.copy2(source_path, dest)
    return dest


def list_generated_images(product: Product) -> list[Path]:
    """List รูปที่ gen แล้วของสินค้า"""
    output_dir = get_output_dir(product)
    gen_dir = output_dir / "generated"
    if not gen_dir.exists():
        return []
    return sorted(gen_dir.glob("gen-*"))


def validate_generated_image(image_path: Path) -> dict:
    """ตรวจเบื้องต้นว่ารูปที่ gen ใช้ได้"""
    result = {"valid": True, "issues": []}

    if not image_path.exists():
        result["valid"] = False
        result["issues"].append("ไฟล์ไม่พบ")
        return result

    size = image_path.stat().st_size
    if size < 10_000:  # < 10KB น่าจะเป็นรูปเสีย
        result["valid"] = False
        result["issues"].append(f"ไฟล์เล็กเกินไป ({size} bytes)")

    if size > 20_000_000:  # > 20MB ใหญ่เกินไป
        result["issues"].append(f"ไฟล์ใหญ่มาก ({size // 1_000_000} MB)")

    ext = image_path.suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
        result["issues"].append(f"format ไม่ปกติ: {ext}")

    return result
