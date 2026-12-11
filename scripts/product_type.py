"""
product_type — normalize product_type และจัดกลุ่มเป็น family สำหรับ dedup
family keywords อยู่ใน config/product_types.json (ตัวแรกที่ match ชนะ)

ตัวอย่าง: "portable_fan", "standing_fan", "GOOJODOQ พัดลมตั้งโต๊ะ" → "fan"
"""

import json
import re
from functools import lru_cache
from pathlib import Path

_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "product_types.json"
_SLUG_RE = re.compile(r"[^a-z0-9ก-๙]+")
_ASCII_RE = re.compile(r"^[a-z0-9 ]+$")
# slug ยาวกว่านี้ถือว่าเป็นคำบรรยาย ไม่ใช่ type slug — ใช้ family หรือคืนค่าว่าง
_MAX_SLUG_WORDS = 4


_TONE_RE = re.compile("[\u0e47-\u0e4c]")  # วรรณยุกต์ + ไม้ไต่คู้ + การันต์ (ม๊อบ = ม็อบ)


@lru_cache(maxsize=1)
def _load_families() -> tuple[tuple[str, tuple[re.Pattern[str] | str, ...]], ...]:
    """โหลด family list; keyword ภาษาอังกฤษ match แบบ word boundary, ภาษาไทย match แบบ substring"""
    try:
        raw = json.loads(_CONFIG_PATH.read_text(encoding="utf-8")).get("families", [])
    except (OSError, json.JSONDecodeError):
        return ()
    families = []
    for family, keywords in raw:
        compiled: list[re.Pattern[str] | str] = []
        for kw in keywords:
            kw_norm = _TONE_RE.sub("", kw.lower().replace("_", " ")).strip()
            if _ASCII_RE.match(kw_norm):
                compiled.append(re.compile(rf"(?<![a-z0-9]){re.escape(kw_norm)}(?![a-z0-9])"))
            else:
                compiled.append(kw_norm)
        families.append((family, tuple(compiled)))
    return tuple(families)


def _prepare_text(text: str) -> str:
    """lowercase + แปลง _ - เป็นช่องว่าง เพื่อให้ slug กับชื่อสินค้าเทียบแบบเดียวกัน"""
    return _TONE_RE.sub("", re.sub(r"[_\-/]+", " ", (text or "").lower()))


def infer_type_family(text: str) -> str:
    """คืน family slug จากชื่อสินค้าหรือ product_type; คืน "" ถ้าไม่ match family ใดเลย"""
    prepared = _prepare_text(text)
    if not prepared.strip():
        return ""
    for family, keywords in _load_families():
        for kw in keywords:
            if isinstance(kw, str):
                if kw in prepared:
                    return family
            elif kw.search(prepared):
                return family
    return ""


def normalize_product_type(raw: str) -> str:
    """แปลง product_type ให้เป็น snake_case slug สั้น
    - ถ้า match family → คืน family
    - ถ้าเป็น slug สั้น (≤ 4 คำ) → คืน slug
    - ถ้าเป็นคำบรรยายยาวที่ไม่ match family → คืน ""
    """
    family = infer_type_family(raw)
    if family:
        return family
    slug = _SLUG_RE.sub("_", (raw or "").lower()).strip("_")
    if not slug or slug.count("_") + 1 > _MAX_SLUG_WORDS:
        return ""
    return slug


def type_key(product_type: str, name: str = "") -> str:
    """key ที่ใช้เทียบซ้ำ: family จาก product_type ก่อน แล้วค่อย fallback ไปที่ชื่อสินค้า"""
    return normalize_product_type(product_type) or infer_type_family(name)
