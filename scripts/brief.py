"""
brief — render image-generation.md จาก brief.json (0 AI tokens)

AI เขียนแค่ส่วน creative ใน `brief.json` (สินค้า ฉาก 4 shot) แล้ว script ประกอบ:
- block ตายตัว: camera / negative / shot-role keyword / power cord / storage after-state
- final prompt ทั้ง 4 shot → Codex ส่งเข้า image_gen ตามตัวอักษร ไม่ต้องแต่งเพิ่ม

ค่าตายตัวของ prompt อยู่ที่ไฟล์นี้ที่เดียว (rules/image.md อ้างถึง ไม่ copy ซ้ำ)

Usage:
    python3 scripts/pipeline.py render-brief --package <dir>
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

REF_PATH = "original/ref-512.webp"

CAMERA_BLOCK = (
    "natural smartphone photo, clear product, believable scale and perspective, realistic contact and light, "
    "product resting firmly on surface with soft shadow underneath, one-directional natural light from window "
    "or single ambient source creating realistic uneven shadows"
)
NEGATIVE_BLOCK = (
    "NOT studio lighting, NOT advertising style, NOT artificial clutter, NOT dirt, NOT deliberate blur or camera shake, "
    "NOT invented product details, NOT fake logos or promotional text, NOT floating, NOT hovering above surface, "
    "NOT unrealistic scale, NOT showroom, NOT interior design magazine photo, NOT CGI, NOT 3D render, "
    "NOT perfectly even lighting, NOT symmetrical composition"
)
CORD_TEMPLATE = "power cord visible exiting from {exit}, running naturally along {route} and off-frame toward an outlet"

# (key ใน brief.json, ชื่อไฟล์, role, keyword บังคับนำหน้า shot)
SHOTS = (
    ("hero", "01-hero.png", "01-hero", "medium shot"),
    ("close_up", "02-close-up.png", "02-close-up", "camera SUBSTANTIALLY closer than 01-hero"),
    ("wide_angle", "03-wide-angle.png", "03-wide-angle", "camera NOTICEABLY farther back than 01-hero"),
    ("context", "04-context.png", "04-context",
     "hand and forearm only, NO face, NO full person; candid smartphone snapshot of a real person mid-use in a lived-in Thai home, "
     "product at TRUE real-life size relative to the hand (check against the reference), relaxed natural grip with "
     "anatomically correct fingers, the motion exactly as the product is really used (correct angle, direction and contact "
     "point), same light direction and color temperature as 01-hero, no posed or advertising-style hands"),
)

# โครง brief.json ที่ prepare สร้างให้ — AI เติมเฉพาะค่าว่าง
BRIEF_TEMPLATE = {
    "product": "",          # EN: รูปร่าง สี วัสดุ แบรนด์ที่เห็นใน ref-512 (product truth)
    "scene": "",            # EN: ห้อง/แสง/ของประกอบ 1-2 ชิ้น ใช้ร่วม 4 shot
    "grounding": "",        # EN: สินค้าวางบนอะไร เช่น "wooden kitchen counter"
    "is_electric": False,   # true -> ต้องมี cord ทุก shot
    "cord_exit": "",        # EN: เช่น "the back of the base" (เมื่อ is_electric)
    "cord_route": "",       # EN: เช่น "the counter" (เมื่อ is_electric)
    "storage_after_state": "",  # EN: ของที่ใส่ใน hero ถ้าเป็นสินค้าเก็บของ เช่น "2-4 spice jars placed loosely"
    "shots": {"hero": "", "close_up": "", "wide_angle": "", "context": ""},
}

_PERCENT_RE = re.compile(r"\d+\s*%")
_HAND_RE = re.compile(r"\b(hand|hands|forearm|arm|fingers|wrist)\b", re.I)


def validate_brief(brief: dict) -> list[str]:
    """คืน list error (ว่าง = ผ่าน)"""
    errors: list[str] = []
    for key in ("product", "scene", "grounding"):
        if not str(brief.get(key, "")).strip():
            errors.append(f"{key}: ว่าง")
    shots = brief.get("shots") or {}
    for key, _file, _role, _kw in SHOTS:
        text = str(shots.get(key, "")).strip()
        if not text:
            errors.append(f"shots.{key}: ว่าง")
        elif _PERCENT_RE.search(text):
            errors.append(f"shots.{key}: ห้ามบังคับขนาดเป็น %")
    if shots.get("context") and not _HAND_RE.search(str(shots["context"])):
        errors.append("shots.context: ต้องมี action ของมือ/แขน (hand/forearm)")
    if brief.get("is_electric") and not (str(brief.get("cord_exit", "")).strip() and str(brief.get("cord_route", "")).strip()):
        errors.append("is_electric=true แต่ cord_exit/cord_route ว่าง")
    return errors


def build_prompt(brief: dict, key: str) -> str:
    """ประกอบ final prompt ของ shot เดียว — ลำดับ: role, reference, product, scene, shot, extras, camera, negatives"""
    _k, file_name, role, keyword = next(s for s in SHOTS if s[0] == key)
    parts = [
        f"Create one square 1:1 Authentic Commercial UGC smartphone photo for {file_name}, role {role}.",
        f"Use attached {REF_PATH} as the sole source of product truth for shape, color and material; "
        "ignore listing marketing graphics, claims, background and composition.",
        f"Product truth: {brief['product'].strip()}",
        f"Shared scene across the set: {brief['scene'].strip()}",
        f"Product rests firmly on {brief['grounding'].strip()} with visible contact and a soft shadow.",
        f"Follow this shot brief exactly: {keyword} - {brief['shots'][key].strip()}",
    ]
    if key == "hero" and str(brief.get("storage_after_state", "")).strip():
        parts.append(f"Show the after state, not an empty showroom: {brief['storage_after_state'].strip()}.")
    if brief.get("is_electric"):
        parts.append(CORD_TEMPLATE.format(exit=brief["cord_exit"].strip(), route=brief["cord_route"].strip()) + ".")
    parts.append(f"Camera: {CAMERA_BLOCK}.")
    parts.append(f"Negatives: {NEGATIVE_BLOCK}.")
    return " ".join(parts)


def render_markdown(brief: dict, product: dict, today: str | None = None) -> str:
    today = today or datetime.now(ZoneInfo("Asia/Bangkok")).date().isoformat()
    name = product.get("product_name") or product.get("name") or ""
    lines = [
        f"# Image Generation Brief — {name}",
        "",
        f"**item_id:** {product.get('item_id', '')}",
        f"**product_type:** {product.get('product_type', '')}",
        f"**ref_image:** {REF_PATH}",
        f"**created_at:** {today}",
        "**status:** brief_ready",
        "**source:** brief.json (rendered by scripts/brief.py — แก้ที่ brief.json แล้ว render ใหม่)",
        "",
        "## Final prompts",
        "",
        "Codex: ส่ง prompt ด้านล่างเข้า image_gen ตามตัวอักษร แนบ ref-512 ทุก call; "
        "01-hero ก่อน แล้ว 02/03/04 parallel; ห้ามแก้ prompt",
        "",
    ]
    for key, file_name, _role, _kw in SHOTS:
        lines += [f"### {file_name}", "", "```text", build_prompt(brief, key), "```", ""]
    lines += [
        "## Provenance log",
        "| Shot | Provider | Generated at | File |",
        "|---|---|---|---|",
    ]
    for _key, file_name, role, _kw in SHOTS:
        lines.append(f"| {role} | | | generated/{file_name} |")
    return "\n".join(lines) + "\n"


_PROMPT_BLOCK_RE = re.compile(r"^### (\S+\.png)\s*\n+```text\n(.*?)\n```", re.M | re.S)


def parse_final_prompts(markdown: str) -> dict[str, str]:
    """อ่าน final prompt ต่อ shot จาก image-generation.md ที่ render แล้ว → {file_name: prompt}"""
    return {m.group(1): m.group(2).strip() for m in _PROMPT_BLOCK_RE.finditer(markdown)}


def render_package(pkg: Path) -> dict:
    """อ่าน brief.json + product.json → เขียน image-generation.md (เฉพาะเมื่อ validate ผ่าน)"""
    brief_path = pkg / "brief.json"
    if not brief_path.exists():
        return {"ok": False, "errors": [f"ไม่พบ {brief_path}"]}
    brief = json.loads(brief_path.read_text(encoding="utf-8"))
    errors = validate_brief(brief)
    if errors:
        return {"ok": False, "errors": errors}
    product = json.loads((pkg / "product.json").read_text(encoding="utf-8"))
    out = pkg / "image-generation.md"
    out.write_text(render_markdown(brief, product), encoding="utf-8")
    return {"ok": True, "errors": [], "output": str(out)}
