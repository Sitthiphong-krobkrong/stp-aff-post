"""
pack_layout — ที่เดียวที่รู้ชื่อไฟล์รูป + โฟลเดอร์ gen ของ pack (docs/plans/before-after-flow.md ข้อ 2.1)

layout   gen dir     image names                                         roles
legacy   generated/  01-hero, 02-close-up, 03-wide-angle, 04-context     hero close_up wide_angle context
ba-v1    images/     1-problem, 2-product, 3-in-use, 4-result            problem product in_use result

อ่าน field `layout` จาก product.json แล้วค่อย post.json; ไม่มี/อ่านไม่ได้ = legacy (ไม่มี flag global)
ห้าม import module อื่นใน scripts/ จากไฟล์นี้ (กัน import วน; ทุก module เรียกไฟล์นี้ได้)
"""

from __future__ import annotations

import json
from pathlib import Path

LEGACY = "legacy"
BA_V1 = "ba-v1"
LAYOUTS = (LEGACY, BA_V1)

# ค่าคงที่ของแต่ละ layout: (gen dir, image names, roles)
_SPECS = {
    LEGACY: (
        "generated",
        ("01-hero.png", "02-close-up.png", "03-wide-angle.png", "04-context.png"),
        ("hero", "close_up", "wide_angle", "context"),
    ),
    BA_V1: (
        "images",
        ("1-problem.png", "2-product.png", "3-in-use.png", "4-result.png"),
        ("problem", "product", "in_use", "result"),
    ),
}

# alias สำหรับ module ที่ต้องมีค่าคงที่ระดับ module (เช่น IMAGE_NAMES เดิม)
LEGACY_GEN_DIR, LEGACY_IMAGE_NAMES, LEGACY_ROLES = _SPECS[LEGACY]


def _read_layout_field(path: Path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data.get("layout") if isinstance(data, dict) else None


def default_layout() -> str:
    """layout ของ pack ใหม่ จาก config/settings.toml [pack] default_layout; อ่านไม่ได้/ค่าแปลก = legacy"""
    try:
        import tomllib
        cfg = tomllib.loads((Path(__file__).resolve().parent.parent / "config" / "settings.toml").read_text(encoding="utf-8"))
        value = (cfg.get("pack") or {}).get("default_layout", LEGACY)
    except (OSError, ValueError, ImportError):
        return LEGACY
    return value if value in LAYOUTS else LEGACY


def layout_of(pack) -> str:
    """"legacy" | "ba-v1" จาก field `layout` ของ product.json / post.json; ไม่มี = legacy; ค่าแปลก = ValueError"""
    pack = Path(pack)
    for name in ("product.json", "post.json"):
        value = _read_layout_field(pack / name)
        if value in (None, ""):
            continue
        if value not in LAYOUTS:
            raise ValueError(f"unknown pack layout {value!r} in {pack / name}; expected one of {LAYOUTS}")
        return value
    return LEGACY


def image_names(pack) -> tuple[str, ...]:
    """ชื่อไฟล์รูป 4 ใบตามลำดับของ pack"""
    return _SPECS[layout_of(pack)][1]


def gen_dir(pack) -> Path:
    """โฟลเดอร์รูปที่ยังไม่มีตัวหนังสือของ pack (legacy = generated/, ba-v1 = images/)"""
    pack = Path(pack)
    return pack / _SPECS[layout_of(pack)][0]


def roles(pack) -> tuple[str, ...]:
    """role key ของแต่ละรูป เรียงตาม image_names(pack)"""
    return _SPECS[layout_of(pack)][2]


def image_stems(pack) -> tuple[str, ...]:
    """ชื่อรูปไม่รวมนามสกุล (ใช้กับ BEATS ของ video)"""
    return tuple(Path(n).stem for n in image_names(pack))


def gen_dirname(layout: str | None = None) -> str:
    """ชื่อโฟลเดอร์ gen จาก layout ที่รู้แล้ว (ใช้ตอนยังไม่มี pack บนดิสก์ เช่น render brief); None/ว่าง = legacy"""
    layout = layout or LEGACY
    if layout not in LAYOUTS:
        raise ValueError(f"unknown pack layout {layout!r}; expected one of {LAYOUTS}")
    return _SPECS[layout][0]
