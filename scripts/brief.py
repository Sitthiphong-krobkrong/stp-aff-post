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

from scripts.pack_layout import BA_V1, LEGACY, gen_dirname

REF_PATH = "original/ref-512.webp"

CAMERA_BLOCK = (
    "natural smartphone photo, clear product, believable scale and perspective, realistic contact and light, "
    "product resting firmly on surface with soft shadow underneath, one-directional natural light from window "
    "or single ambient source creating realistic uneven shadows"
)
NEGATIVE_BLOCK = (
    "NOT studio lighting, NOT advertising style, NOT artificial clutter, NOT dirt, NOT deliberate blur or camera shake, "
    "NOT invented product details, NOT fake logos or promotional text, NOT real brand logos, swooshes, stripes or letters on any prop or garment (all props plain unbranded), NOT floating, NOT hovering above surface, "
    "NOT unrealistic scale, NOT showroom, NOT interior design magazine photo, NOT CGI, NOT 3D render, "
    "NOT perfectly even lighting, NOT symmetrical composition"
)
# lock ค่าเริ่มต้นของ composition (STP 2026-12-12): กลางภาพ, ไม่มีโลโก้แบรนด์เพิ่ม, 1 ชิ้นเท่านั้น
# brief.json ใส่ "multi_item": true เมื่อสินค้าเป็นเซ็ต/หลายชิ้นจริง (ปิดเฉพาะ lock single-unit)
LOCK_CENTERED = "product centered in frame with comfortable margin on all sides, never cropped or touching the frame edge"
LOCK_NO_LOGO = "no brand logo, no added text or lettering anywhere, except exactly what is printed on the product in the reference"
LOCK_SINGLE = "exactly ONE unit of the product (a single item, never a pair, duplicate or stack)"
LOCKED_SHOTS = ("hero", "close_up", "wide_angle")  # context เป็นภาพมือใช้งาน ไม่บังคับกลางภาพ
CORD_TEMPLATE = "power cord visible exiting from {exit}, running naturally along {route} and off-frame toward an outlet"

# (key ใน brief.json, ชื่อไฟล์, role, keyword บังคับนำหน้า shot)
SHOTS = (
    ("hero", "01-hero.png", "01-hero", "medium shot"),
    ("close_up", "02-close-up.png", "02-close-up", "camera SUBSTANTIALLY closer than 01-hero"),
    ("wide_angle", "03-wide-angle.png", "03-wide-angle", "camera NOTICEABLY farther back than 01-hero"),
    ("context", "04-context.png", "04-context",
     ("hand and forearm only, NO face, NO full person; candid smartphone snapshot of a real person mid-use in a lived-in Thai home, "
     "product at TRUE real-life size relative to the hand (check against the reference), relaxed natural grip with "
     "anatomically correct fingers, the motion exactly as the product is really used (correct angle, direction and contact "
     "point), same light direction and color temperature as 01-hero, no posed or advertising-style hands")),
)

# layout ba-v1 (docs/plans/before-after-flow.md ข้อ 3 P1): wave 1 gen-from-ref (product, in_use); wave 2 edit จากรูป wave 1 (problem, result)
BA_SHOTS = (
    ("product", "2-product.png", "2-product", "medium shot, product alone and centered"),
    ("in_use", "3-in-use.png", "3-in-use",
     ("hand and forearm only, NO face, NO full person; candid smartphone snapshot of a real person mid-use in a lived-in Thai home, "
     "product at TRUE real-life size relative to the hand (check against the reference), relaxed natural grip with "
     "anatomically correct fingers, the motion exactly as the product is really used (correct angle, direction and contact "
     "point), same light direction and color temperature as 2-product, no posed or advertising-style hands")),
)
BA_EDIT_SHOTS = (
    ("problem", "1-problem.png", "1-problem"),
    ("result", "4-result.png", "4-result"),
)
BA_EDIT_BASES = ("in_use", "product")
BA_WAVE1 = tuple(f for _k, f, _r, _kw in BA_SHOTS)
BA_WAVE2 = tuple(f for _k, f, _r in BA_EDIT_SHOTS)
BA_LOCKED_SHOTS = ("product",)

# gen_mode "edit-from-1" (docs/plans/optimize-pack-flow.md P1): gen 1-problem ครั้งเดียว (ไม่ใช้ room plate, ไม่แนบ ref)
# แล้ว edit 2-product / 3-in-use / 4-result จาก 1-problem ขนานกัน (ฉากเดียวกันทุกใบ)
GEN_EDIT_FROM_1 = "edit-from-1"
EDIT1_BASE_FILE = "1-problem.png"
EDIT1_SHOTS = (  # (key, file, role) ที่ edit จาก 1-problem
    ("product", "2-product.png", "2-product"),
    ("in_use", "3-in-use.png", "3-in-use"),
    ("result", "4-result.png", "4-result"),
)
EDIT1_FIRST = ("problem", "1-problem.png", "1-problem")
EDIT1_TEMPLATE = (
    "Edit the attached scene image {base}. Keep EXACTLY the same room, window, furniture, props, camera position, "
    "angle, lens and light. Use attached {ref} as the sole source of product truth for shape, colour and material. "
    "Change only: {change}. Output one square 1:1 smartphone photo for {file_name}, role {role}."
)
EDIT_TEMPLATE = (
    "Edit the attached scene reference {base}. Keep EXACTLY the same room, window, props, camera angle and light. "
    "Change only: {change}. Output one square 1:1 smartphone photo for {file_name}, role {role}."
)

# โครง brief.json ที่ prepare สร้างให้ — AI เติมเฉพาะค่าว่าง
BRIEF_TEMPLATE = {
    "room": "",             # room library id (config/room_plates.json) — prepare เติมจาก product_type; ว่าง = ใช้ mapping
    "product": "",          # EN: รูปร่าง สี วัสดุ แบรนด์ที่เห็นใน ref-512 (product truth)
    "scene": "",            # EN: ตำแหน่งสินค้าใน room (zone) เท่านั้น — ห้อง/เฟอร์นิเจอร์/แสง lock ใน room plate แล้ว
    "grounding": "",        # EN: สินค้าวางบนอะไร เช่น "wooden kitchen counter"
    "is_electric": False,   # true -> ต้องมี cord ทุก shot
    "cord_exit": "",        # EN: เช่น "the back of the base" (เมื่อ is_electric)
    "cord_route": "",       # EN: เช่น "the counter" (เมื่อ is_electric)
    "storage_after_state": "",  # EN: ของที่ใส่ใน hero ถ้าเป็นสินค้าเก็บของ เช่น "2-4 spice jars placed loosely"
    "shots": {"hero": "", "close_up": "", "wide_angle": "", "context": ""},
}

BA_BRIEF_TEMPLATE = {
    **{k: v for k, v in BRIEF_TEMPLATE.items() if k != "shots"},
    "layout": BA_V1,
    "shots": {"problem": "", "product": "", "in_use": "", "result": ""},
    "edit_base": "in_use",  # รูป wave 1 ที่ใช้เป็นฐานแก้ (in_use หรือ product)
    "changes": {"problem": "", "result": ""},  # บอกเฉพาะสิ่งที่เปลี่ยนจากรูปฐาน
    # size lock: ขนาดจริงของสินค้า + ของอ้างอิงในฉาก (ต้องมีหน่วย cm) ใส่ใน prompt ทุกใบ กัน scale/กล้องเพี้ยน
    "size_lock": {"product": "", "anchor": ""},
    "action_direction": "",  # EN: ทิศ action ทางเดียวของ Reel เช่น "the blind descends DOWNWARD only" (ใช้ใน reel-prompt)
}

# brief ของ pack ใหม่ (gen_mode edit-from-1): gen 1-problem ครั้งเดียว แล้ว edit 2-4 จากใบ 1 (ไม่ใช้ room plate)
BA_EDIT1_TEMPLATE = {
    **{k: v for k, v in BA_BRIEF_TEMPLATE.items() if k not in ("edit_base", "changes", "size_lock")},
    "gen_mode": GEN_EDIT_FROM_1,
    # hook (TH): สถานการณ์จริงที่เลือกคู่กับ used_for ก่อน gen; กำหนดฉากใบ 1 และใช้ซ้ำใน caption บรรทัดแรก/callout ใบ 1/Reel 1.5 วิแรก
    # (rules/hook-callout-guide.md; ห้ามระบุราคาเป๊ะ)
    "hook": "",
    "used_for": "",  # EN: สินค้าใช้ทำอะไร เช่น "exercise on the floor at home" (กัน prompt เดาการใช้งาน)
    "changes": {"product": "", "in_use": "", "result": ""},  # เฉพาะสิ่งที่เปลี่ยนจาก 1-problem
    # size lock แบบความสัมพันธ์ในภาพ (ไม่ใช้ cm): relation เช่น "the blind fits exactly inside the window frame";
    # hand_scale เช่น "the hand is about as wide as three slats"
    "size_lock": {"relation": "", "hand_scale": ""},
    # box normalized [x0,y0,x1,y1] ในใบ 1 ที่อนุญาตให้ภาพเปลี่ยน (เช่น หน้าต่าง + จุดแสงบนโซฟา); pre_qa เช็ค 2-product/4-result
    "edit_region": [],
}

_PERCENT_RE = re.compile(r"\d+\s*%")
_HAND_RE = re.compile(r"\b(hand|hands|forearm|arm|fingers|wrist)\b", re.IGNORECASE)


def resolve_room(brief: dict, product_type: str = "") -> str:
    """brief.room ชนะ; ว่าง -> mapping จาก product_type (config/room_plates.json)"""
    from scripts.room_plates import room_for_type
    return str(brief.get("room") or "").strip() or room_for_type(product_type)


def _forbidden_hits(brief: dict, room: str) -> list[str]:
    """คำใน never list ของห้องที่โผล่ใน scene/shots (ยกเว้นคำที่เป็นตัวสินค้าเอง เช่น LED mirror)"""
    from scripts.room_plates import never_list
    product = str(brief.get("product", "")).lower()
    text = " ".join([str(brief.get("scene", ""))] + [str(v) for v in (brief.get("shots") or {}).values()]).lower()
    hits = []
    for item in never_list(room):
        term = item.lower()
        if len(term.split()) > 2 or term.split()[0] in ("second", "extra", "people", "pets"):
            continue  # วลีกว้าง/บริบท ให้ QA ภาพตัดสิน
        if re.search(rf"\b{re.escape(term)}s?\b", text) and term not in product:
            hits.append(item)
    return hits


def brief_layout(brief: dict, product: dict | None = None) -> str:
    """layout ของ brief: product.json > brief.json; ไม่มี = legacy"""
    return str((product or {}).get("layout") or brief.get("layout") or LEGACY)


_CM_RE = re.compile(r"\d+(\.\d+)?\s*(x|X|\u00d7|-|to)?\s*(\d+(\.\d+)?)?\s*(cm|mm|m)\b")


def _validate_size_lock(brief: dict) -> list[str]:
    """size_lock.product = ขนาดจริงจาก listing, size_lock.anchor = ของอ้างอิงในฉากพร้อมขนาดจริง (ต้องมีตัวเลข+หน่วย)"""
    lock = brief.get("size_lock") or {}
    errors = []
    for key in ("product", "anchor"):
        text = str(lock.get(key, "")).strip()
        if not text:
            errors.append(f"size_lock.{key}: ว่าง (ใส่ขนาดจริงพร้อมหน่วย cm/mm/m)")
        elif not _CM_RE.search(text):
            errors.append(f"size_lock.{key}: ไม่พบตัวเลข+หน่วย (cm/mm/m)")
    return errors


def is_edit_from_1(brief: dict) -> bool:
    return brief.get("gen_mode") == GEN_EDIT_FROM_1


def _validate_relational_lock(brief: dict) -> list[str]:
    lock = brief.get("size_lock") or {}
    errors = []
    for key in ("relation", "hand_scale"):
        text = str(lock.get(key, "")).strip()
        if not text:
            errors.append(f"size_lock.{key}: ว่าง (บอกความสัมพันธ์ในภาพ เช่น พอดีกรอบหน้าต่าง; ไม่ต้องใช้ cm)")
        elif _CM_RE.search(text):
            errors.append(f"size_lock.{key}: ห้ามใช้ตัวเลข cm/mm/m (ไม่ได้ผลกับ image_gen) ใช้ความสัมพันธ์ในภาพแทน")
    return errors


def size_lock_text(brief: dict) -> str:
    lock = brief.get("size_lock") or {}
    if is_edit_from_1(brief):
        if not str(lock.get("relation", "")).strip():
            return ""
        hand = f"; {lock['hand_scale'].strip().rstrip('.')}" if str(lock.get("hand_scale", "")).strip() else ""
        return (f"SCALE LOCK: {lock['relation'].strip().rstrip('.')}{hand}; keep the same camera height, distance "
                "and lens as 1-problem")
    if not (str(lock.get("product", "")).strip() and str(lock.get("anchor", "")).strip()):
        return ""
    return (f"SIZE LOCK: the product is {lock['product'].strip().rstrip('.')} in real life and the reference object in the scene is "
            f"{lock['anchor'].strip().rstrip('.')}; keep this exact size ratio and the same camera height, distance and lens "
            "as the other images of this set")


def _validate_ba_edit1(brief: dict) -> list[str]:
    errors: list[str] = []
    shots = brief.get("shots") or {}
    changes = brief.get("changes") or {}
    if not str(shots.get("problem", "")).strip():
        errors.append("shots.problem: ว่าง (ฉากใบ 1)")
    if not str(brief.get("used_for", "")).strip():
        errors.append("used_for: ว่าง (สินค้าใช้ทำอะไร)")
    from scripts.callout_lint import lint_hook
    if not str(brief.get("hook", "")).strip():
        errors.append("hook: ว่าง (เลือก hook คู่กับ used_for ก่อน gen; rules/hook-callout-guide.md)")
    else:
        errors += [f"hook: {m}" for m in lint_hook(brief["hook"])]
    for key, _f, _r in EDIT1_SHOTS:
        text = str(changes.get(key, "")).strip()
        if not text:
            errors.append(f"changes.{key}: ว่าง (บอกเฉพาะสิ่งที่เปลี่ยนจาก 1-problem)")
        elif _PERCENT_RE.search(text):
            errors.append(f"changes.{key}: ห้ามบังคับขนาดเป็น %")
    if changes.get("in_use") and not _HAND_RE.search(str(changes["in_use"])):
        errors.append("changes.in_use: ต้องมี action ของมือ/แขน (hand/forearm)")
    errors += _validate_relational_lock(brief)
    for box in brief.get("edit_region") or []:
        if not (isinstance(box, (list, tuple)) and len(box) == 4 and all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in box)
                and box[0] < box[2] and box[1] < box[3]):
            errors.append(f"edit_region: box ต้องเป็น [x0,y0,x1,y1] 0..1 และ x0<x1, y0<y1 (พบ {box})")
    return errors


def _validate_ba(brief: dict) -> list[str]:
    if is_edit_from_1(brief):
        return _validate_ba_edit1(brief)
    errors: list[str] = []
    shots = brief.get("shots") or {}
    changes = brief.get("changes") or {}
    for key in ("problem", "product", "in_use", "result"):
        text = str(shots.get(key, "")).strip()
        if not text:
            errors.append(f"shots.{key}: ว่าง")
        elif _PERCENT_RE.search(text):
            errors.append(f"shots.{key}: ห้ามบังคับขนาดเป็น %")
    if shots.get("in_use") and not _HAND_RE.search(str(shots["in_use"])):
        errors.append("shots.in_use: ต้องมี action ของมือ/แขน (hand/forearm)")
    errors += _validate_size_lock(brief)
    if brief.get("edit_base") not in BA_EDIT_BASES:
        errors.append(f"edit_base: ต้องเป็น 1 ใน {BA_EDIT_BASES}")
    for key in ("problem", "result"):
        if not str(changes.get(key, "")).strip():
            errors.append(f"changes.{key}: ว่าง (บอกเฉพาะสิ่งที่เปลี่ยนจากรูปฐาน)")
    return errors


def validate_brief(brief: dict, product_type: str = "", layout: str = LEGACY) -> list[str]:
    """คืน list error (ว่าง = ผ่าน)"""
    ba = layout == BA_V1
    from scripts.room_plates import room_ids
    errors: list[str] = []
    room = resolve_room(brief, product_type)
    if not room:
        errors.append(f"room: ว่าง และ product_type {product_type!r} ไม่มี mapping — ใส่ room เป็น 1 ใน {room_ids()}")
    elif room not in room_ids():
        errors.append(f"room: ไม่รู้จัก {room!r} (มี {room_ids()})")
    else:
        for hit in _forbidden_hits(brief, room):
            errors.append(f"scene/shots: มี '{hit}' ซึ่งอยู่ใน never list ของ {room}")
    for key in ("product", "scene", "grounding"):
        if not str(brief.get(key, "")).strip():
            errors.append(f"{key}: ว่าง")
    if ba:
        errors += _validate_ba(brief)
    else:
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


def build_edit_prompt(brief: dict, key: str) -> str:
    """prompt แบบ edit-from-image ของ problem/result (layout ba-v1): แก้จากรูปฐาน wave 1 เฉพาะสิ่งที่ระบุใน changes"""
    _k, file_name, role = next(s for s in BA_EDIT_SHOTS if s[0] == key)
    base_key = brief["edit_base"]
    base_file = next(s[1] for s in BA_SHOTS if s[0] == base_key)
    text = EDIT_TEMPLATE.format(base=base_file, change=brief["changes"][key].strip().rstrip("."),
                                file_name=file_name, role=role)
    lock = size_lock_text(brief)
    return f"{text} {lock}." if lock else text


def build_edit1_prompt(brief: dict, key: str, room: str = "") -> str:
    """prompt โหมด edit-from-1: problem = gen ฉากใหม่ (ไม่มี plate/ref); product/in_use/result = edit จาก 1-problem"""
    lock = size_lock_text(brief)
    if key == EDIT1_FIRST[0]:
        scene = [f"Create one square 1:1 Authentic Commercial UGC smartphone photo for {EDIT1_FIRST[1]}, role {EDIT1_FIRST[2]}.",
                 f"Scene: {brief['scene'].strip()}."]
        if room:
            from scripts.room_plates import scene_lock
            scene.insert(1, f"Home setting: {scene_lock(room)}")
        scene += [f"Show the situation BEFORE the product is used: {brief['shots']['problem'].strip().rstrip('.')}.",
                  f"The image must make this everyday situation (Thai hook) obvious at a glance, as a real moment and not a staged setup: \"{brief['hook'].strip()}\".",
                  (f"The product ({brief['product'].strip().rstrip('.')}) is used for: {brief['used_for'].strip().rstrip('.')}. "
                  "The product itself is NOT visible in this image."),
                  f"Camera: {CAMERA_BLOCK}.", f"Negatives: {NEGATIVE_BLOCK}."]
        return " ".join(scene)
    _k, file_name, role = next(s for s in EDIT1_SHOTS if s[0] == key)
    text = EDIT1_TEMPLATE.format(base=EDIT1_BASE_FILE, ref=REF_PATH, change=brief["changes"][key].strip().rstrip("."),
                                 file_name=file_name, role=role)
    parts = [text, f"Product truth: {brief['product'].strip()}"]
    if not brief.get("multi_item"):
        parts.append(LOCK_SINGLE + ".")
    parts.append(LOCK_NO_LOGO + ".")
    if lock:
        parts.append(lock + ".")
    return " ".join(parts)


def build_prompt(brief: dict, key: str, room: str = "", plate: str = "") -> str:
    """ประกอบ final prompt ของ shot เดียว — ลำดับ: role, reference, product, scene, shot, extras, camera, negatives
    room: lock ฉากจาก room library; plate: path plate ที่ approve แล้ว (แนบตอน gen)
    """
    if is_edit_from_1(brief):
        return build_edit1_prompt(brief, key, room)
    if key in [k for k, _f, _r in BA_EDIT_SHOTS]:
        return build_edit_prompt(brief, key)
    _k, file_name, role, keyword = next(s for s in SHOTS + BA_SHOTS if s[0] == key)
    if room:
        from scripts.room_plates import never_list, scene_lock
        scene_parts = [f"Locked home scene (identical in every shot of every post): {scene_lock(room)}"]
        if plate:
            scene_parts.append(
                f"Use attached room plate {plate} as the environment reference: same walls, floor, window position, "
                "furniture, colours and light direction; reframe the camera for this shot but never add, move or "
                "recolour room elements.")
        scene_parts.append(f"Product placement in this room: {brief['scene'].strip()}")
        scene_text = " ".join(scene_parts)
        negatives = f"{NEGATIVE_BLOCK}, NOT " + ", NOT ".join(never_list(room))
    else:
        scene_text = f"Shared scene across the set: {brief['scene'].strip()}"
        negatives = NEGATIVE_BLOCK
    parts = [
        f"Create one square 1:1 Authentic Commercial UGC smartphone photo for {file_name}, role {role}.",
        (f"Use attached {REF_PATH} as the sole source of product truth for shape, color and material; "
        "ignore listing marketing graphics, claims, background and composition."),
        f"Product truth: {brief['product'].strip()}",
        scene_text,
        f"Product rests firmly on {brief['grounding'].strip()} with visible contact and a soft shadow.",
        f"Follow this shot brief exactly: {keyword} - {brief['shots'][key].strip()}",
    ]
    if key == "hero" and str(brief.get("storage_after_state", "")).strip():
        parts.append(f"Show the after state, not an empty showroom: {brief['storage_after_state'].strip()}.")
    locks = [LOCK_NO_LOGO]
    if key in LOCKED_SHOTS or key in BA_LOCKED_SHOTS:
        locks.insert(0, LOCK_CENTERED)
    if not brief.get("multi_item"):
        locks.append(LOCK_SINGLE)
    parts.append("Composition locks: " + "; ".join(locks) + ".")
    if key in [k for k, _f, _r, *_ in BA_SHOTS] and size_lock_text(brief):
        parts.append(size_lock_text(brief) + ".")
    if brief.get("is_electric"):
        parts.append(CORD_TEMPLATE.format(exit=brief["cord_exit"].strip(), route=brief["cord_route"].strip()) + ".")
    parts.append(f"Camera: {CAMERA_BLOCK}.")
    parts.append(f"Negatives: {negatives}.")
    return " ".join(parts)


def render_markdown(brief: dict, product: dict, today: str | None = None) -> str:
    from scripts.room_plates import ROOT, approved_plate
    today = today or datetime.now(ZoneInfo("Asia/Bangkok")).date().isoformat()
    name = product.get("product_name") or product.get("name") or ""
    room = resolve_room(brief, product.get("product_type", ""))
    ba = brief_layout(brief, product) == BA_V1
    edit1 = ba and is_edit_from_1(brief)
    plate_path = approved_plate(room) if room and not edit1 else None  # edit-from-1 เลิกใช้ plate
    plate = str(plate_path.relative_to(ROOT)) if plate_path else ""
    lines = [
        f"# Image Generation Brief — {name}",
        "",
        f"**item_id:** {product.get('item_id', '')}",
        f"**product_type:** {product.get('product_type', '')}",
        f"**ref_image:** {REF_PATH}",
        f"**room:** {room}",
        f"**room_plate:** {plate or ('(ไม่ใช้ — gen_mode edit-from-1)' if edit1 else '(ยังไม่ approve — lock ด้วยข้อความอย่างเดียว)')}",
        f"**created_at:** {today}",
        "**status:** brief_ready",
        "**source:** brief.json (rendered by scripts/brief.py — แก้ที่ brief.json แล้ว render ใหม่)",
        "",
        "## Final prompts",
        "",
        ("Codex: gen 1-problem ครั้งเดียว (ไม่แนบ ref/plate) แล้ว edit 2-product + 3-in-use + 4-result จาก 1-problem "
         "ขนาน แนบ 1-problem + ref-512 เป็น -i; ห้ามแก้ prompt" if edit1 else
         "Codex: wave 1 (2-product + 3-in-use) gen จาก ref-512 parallel; wave 2 (1-problem + 4-result) "
         "edit จากรูป wave 1 ที่ผ่าน pre-QA แนบรูปฐานเป็น -i; ห้ามแก้ prompt" if ba else
         "Codex: ส่ง prompt ด้านล่างเข้า image_gen ตามตัวอักษร แนบ ref-512 ทุก call; "
         "01-hero ก่อน แล้ว 02/03/04 parallel; ห้ามแก้ prompt"),
        "",
    ]
    if edit1:
        order = [EDIT1_FIRST] + list(EDIT1_SHOTS)
    elif ba:
        order = [(k, f, r) for k, f, r, _kw in BA_SHOTS] + list(BA_EDIT_SHOTS)
        order.sort(key=lambda t: t[1])
    else:
        order = [(k, f, r) for k, f, r, _kw in SHOTS]
    for key, file_name, _role in order:
        lines += [f"### {file_name}", "", "```text", build_prompt(brief, key, room, plate), "```", ""]
    lines += [
        "## Provenance log",
        "| Shot | Provider | Generated at | File |",
        "|---|---|---|---|",
    ]
    gdir = gen_dirname(product.get("layout") or brief.get("layout"))
    for _key, file_name, role in order:
        lines.append(f"| {role} | | | {gdir}/{file_name} |")
    return "\n".join(lines) + "\n"


_ROOM_PLATE_RE = re.compile(r"^\*\*room_plate:\*\* (\S+\.png)\s*$", re.MULTILINE)


def parse_room_plate(markdown: str) -> str:
    """path plate (relative repo root) จาก header image-generation.md; "" ถ้าไม่มี/ยังไม่ approve"""
    m = _ROOM_PLATE_RE.search(markdown)
    return m.group(1) if m else ""


_PROMPT_BLOCK_RE = re.compile(r"^### (\S+\.png)\s*\n+```text\n(.*?)\n```", re.MULTILINE | re.DOTALL)


def parse_final_prompts(markdown: str) -> dict[str, str]:
    """อ่าน final prompt ต่อ shot จาก image-generation.md ที่ render แล้ว → {file_name: prompt}"""
    return {m.group(1): m.group(2).strip() for m in _PROMPT_BLOCK_RE.finditer(markdown)}


def render_package(pkg: Path) -> dict:
    """อ่าน brief.json + product.json → เขียน image-generation.md (เฉพาะเมื่อ validate ผ่าน)"""
    brief_path = pkg / "brief.json"
    if not brief_path.exists():
        return {"ok": False, "errors": [f"ไม่พบ {brief_path}"]}
    brief = json.loads(brief_path.read_text(encoding="utf-8"))
    product = json.loads((pkg / "product.json").read_text(encoding="utf-8"))
    errors = validate_brief(brief, product.get("product_type", ""), brief_layout(brief, product))
    if errors:
        return {"ok": False, "errors": errors}
    out = pkg / "image-generation.md"
    out.write_text(render_markdown(brief, product), encoding="utf-8")
    return {"ok": True, "errors": [], "output": str(out)}
