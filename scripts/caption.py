"""
CAPTION — gen caption ภาษาไทย casual สำหรับ FB post
ตาม style guide: hook จากคุณสมบัติจริง, ไม่พูดราคา, ไม่อ้าง claim, จบด้วย CTA + link
"""

from scripts.scrape import Product

# สำนวนต้องห้าม — ตรวจก่อน return
BANNED_PHRASES = [
    "ห้ามพลาด", "ดีที่สุด", "อันดับ 1", "อันดับหนึ่ง",
    "ขายดีที่สุด", "ถูกที่สุด", "คุ้มที่สุด", "ดีกว่าทุกตัว",
    "เบอร์หนึ่ง", "ที่สุดในตลาด", "การันตี",
]

# CTA templates — สุ่มใช้
CTA_TEMPLATES = [
    "สนใจดูรายละเอียดได้เลย",
    "ใครสนใจลองดู",
    "ดูเพิ่มเติมได้ที่นี่",
    "สนใจกดดูได้เลย",
    "ลองเข้าไปดูรายละเอียด",
]

# Hook templates ตาม category
HOOK_TEMPLATES = {
    "อิเล็กทรอนิกส์": [
        "ใครหา{keyword}ดีๆ ตัวนี้น่าสนใจ",
        "{keyword}ตัวนี้ spec ดีมาก",
        "ลองดู{keyword}ตัวนี้ จุดเด่นคือ{feature}",
    ],
    "ความงาม": [
        "{keyword}ตัวนี้ {feature} เหมาะกับอากาศบ้านเรา",
        "ใครหา{keyword}ดีๆ ตัวนี้{feature}",
        "{keyword}ตัวนี้น่าลอง {feature}",
    ],
    "ของใช้ในบ้าน": [
        "{keyword}ตัวนี้ใช้ดีมาก {feature}",
        "ใครหา{keyword} ตัวนี้{feature} ใช้งานง่าย",
        "แนะนำ{keyword}ตัวนี้ {feature}",
    ],
    "แฟชั่น": [
        "{keyword}ตัวนี้ดีไซน์ดี {feature}",
        "ใครหา{keyword} ตัวนี้{feature}",
        "{keyword}ตัวนี้น่าใช้ {feature}",
    ],
    "default": [
        "{keyword}ตัวนี้น่าสนใจ {feature}",
        "ใครหา{keyword}ดีๆ ลองดูตัวนี้ {feature}",
        "แนะนำ{keyword}ตัวนี้ {feature}",
    ],
}


def extract_features(product: Product) -> list[str]:
    """ดึง feature/keyword จากชื่อสินค้า"""
    name = product.name
    features = []

    # ดึงคำสำคัญจากชื่อ: spec, คุณสมบัติ
    # pattern ทั่วไป: คำในวงเล็บ, คำหลัง spec keywords
    spec_keywords = [
        "กันน้ำ", "กันกระแทก", "ไร้สาย", "Bluetooth", "USB-C", "ชาร์จเร็ว",
        "สแตนเลส", "เก็บอุณหภูมิ", "SPF", "PA+", "แบตอึด", "พกพา",
        "ถักไนลอน", "เบสหนัก", "IPX", "กันแดด", "ไม่อุดตัน",
    ]
    for kw in spec_keywords:
        if kw.lower() in name.lower():
            features.append(kw)

    return features[:3]  # max 3 features


def extract_keyword(product: Product) -> str:
    """ดึงคำหลักของสินค้า (ประเภทสินค้า)"""
    name = product.name
    # เอาคำแรกๆ ที่เป็นประเภทสินค้า
    product_types = [
        "หูฟัง", "แก้วน้ำ", "ครีมกันแดด", "สายชาร์จ", "กระเป๋า",
        "พัดลม", "เคส", "ลำโพง", "คีย์บอร์ด", "เมาส์",
        "หมอน", "ผ้าเช็ดตัว", "ร่ม", "แว่น", "นาฬิกา",
    ]
    for pt in product_types:
        if pt in name:
            return pt
    # fallback: ใช้ 2 คำแรก
    words = name.split()[:2]
    return " ".join(words)


def generate_caption(product: Product) -> str:
    """Gen caption สำหรับ FB post"""
    keyword = extract_keyword(product)
    features = extract_features(product)
    feature_text = " ".join(features) if features else ""

    # เลือก hook template ตาม category
    category = product.category or "default"
    templates = HOOK_TEMPLATES.get(category, HOOK_TEMPLATES["default"])

    # ใช้ hash ของ item_id เพื่อเลือก template แบบ deterministic
    idx = hash(product.item_id or product.name) % len(templates)
    hook = templates[idx].format(keyword=keyword, feature=feature_text)

    # Detail — เอาจากชื่อเต็ม + features ที่เหลือ
    detail_parts = []
    if features:
        remaining = [f for f in features if f not in hook]
        if remaining:
            detail_parts.append(" ".join(remaining))

    # สร้าง detail ถ้ามีข้อมูลเพิ่ม
    detail = ""
    if product.sales_count and product.sales_count > 1000:
        detail = f"คนซื้อเยอะมาก"
    elif detail_parts:
        detail = " ".join(detail_parts)

    # CTA
    cta_idx = hash(product.item_id or product.name + "cta") % len(CTA_TEMPLATES)
    cta = CTA_TEMPLATES[cta_idx]

    # เริ่มด้วยลิงก์พิกัดตามรูปแบบโพสต์ของ STP Picks
    lines = [f"พิกัด : {product.affiliate_link}", "", hook]
    if detail:
        lines.append(detail)
    lines.append("")
    lines.append(f"{cta}")

    caption = "\n".join(lines)

    # ตรวจสำนวนต้องห้าม
    _validate_caption(caption)

    return caption


def _validate_caption(caption: str):
    """ตรวจว่า caption ไม่มีสำนวนต้องห้าม"""
    lower = caption.lower()
    for phrase in BANNED_PHRASES:
        if phrase.lower() in lower:
            raise ValueError(f"Caption มีสำนวนต้องห้าม: '{phrase}'")


def generate_caption_draft(product: Product) -> dict:
    """Gen caption พร้อม metadata สำหรับ review"""
    caption = generate_caption(product)
    keyword = extract_keyword(product)
    features = extract_features(product)

    return {
        "caption": caption,
        "product_name": product.name,
        "keyword": keyword,
        "features": features,
        "affiliate_link": product.affiliate_link,
        "char_count": len(caption),
        "line_count": len(caption.strip().split("\n")),
    }
