"""
caption_lint — ตรวจ format ของ caption แบบ deterministic (0 AI tokens)

ค่า/กฎ format ของ caption อยู่ที่ไฟล์นี้ที่เดียว — qa_assemble และ `pipeline.py lint-caption` ใช้ร่วมกัน
AI ไม่ต้อง self-check เรื่อง format; เขียนเนื้อหาแล้วรัน lint แทน

Usage:
    python3 scripts/pipeline.py lint-caption --package <dir> [--sync]
"""

from __future__ import annotations

import json
import re
from pathlib import Path

CTA_PREFIX = "พิกัดสินค้า: "
HASHTAG_MIN = 3
HASHTAG_MAX = 6
REQUIRED_HASHTAGS = ("#STPPicks", "#ShopeeAffiliate")
EMOJI_MAX = 2
# สำนวนต้องห้าม (claim เกินจริง)
BANNED_PHRASES = (
    "ห้ามพลาด", "ดีที่สุด", "อันดับ 1", "อันดับหนึ่ง",
    "ขายดีที่สุด", "ถูกที่สุด", "คุ้มที่สุด", "ดีกว่าทุกตัว",
    "เบอร์หนึ่ง", "ที่สุดในตลาด", "การันตี",
    "ร้านระบุ", "ร้านบอก", "ร้านว่า",   # อ้างร้านแทนที่จะบอกสิ่งที่เห็น (STP 21 ธ.ค.)
)
# ห้ามระบุราคาเป๊ะ (ตัวเลข+บาท/฿) ใช้ช่วงคร่าวๆ เช่น "หลักร้อย" — regex เดียวกับ callout_lint
PRICE_RE = re.compile(r"\d[\d,.]*\s*(?:บาท|฿|baht|thb)|(?:ราคา|฿)\s*\d", re.IGNORECASE)

HASHTAG_RE = re.compile(r"(?<!\S)#[^\s#]+")
STYLE_LABEL_RE = re.compile(r"\[Style\s+[^\]]+\]", re.IGNORECASE)
# ช่วง emoji ที่พบบ่อย (รวม ✨ U+2728, ✅ U+2705)
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐⭕]")


def lint_caption(caption: str, affiliate_link: str | None) -> list[tuple[str, str]]:
    """คืน list ของ (error_code, detail); ว่าง = ผ่าน"""
    errors: list[tuple[str, str]] = []
    lines = caption.splitlines()

    if not lines or lines[-1] != f"{CTA_PREFIX}{affiliate_link}":
        errors.append(("CTA_LAST_INVALID", f"บรรทัดสุดท้ายต้องเป็น '{CTA_PREFIX}<affiliate_link>' พอดี"))

    hashtags = HASHTAG_RE.findall(caption)
    non_empty_before_cta = [line for line in lines[:-1] if line.strip()]
    hashtag_line = non_empty_before_cta[-1] if non_empty_before_cta else ""
    if not (HASHTAG_MIN <= len(hashtags) <= HASHTAG_MAX) or len(HASHTAG_RE.findall(hashtag_line)) != len(hashtags):
        errors.append((
            "HASHTAG_COUNT_INVALID",
            f"{HASHTAG_MIN}-{HASHTAG_MAX} hashtags all on one line before CTA (found {len(hashtags)})",
        ))
    missing = [tag for tag in REQUIRED_HASHTAGS if tag not in hashtags]
    if missing:
        errors.append(("HASHTAG_REQUIRED_MISSING", ", ".join(missing)))

    if STYLE_LABEL_RE.search(caption):
        errors.append(("STYLE_LABEL_PRESENT", "ลบ [Style ...] ออก"))

    banned = [p for p in BANNED_PHRASES if p in caption]
    if banned:
        errors.append(("BANNED_PHRASE", ", ".join(banned)))
    if PRICE_RE.search(caption):
        errors.append(("PRICE_EXACT", "ห้ามระบุราคาเป๊ะ (ใช้ช่วงคร่าวๆ เช่น 'หลักร้อย')"))

    emojis = EMOJI_RE.findall(caption)
    if len(emojis) > EMOJI_MAX:
        errors.append(("EMOJI_TOO_MANY", f"max {EMOJI_MAX}, found {len(emojis)}"))
    if "✅" in caption:
        errors.append(("BULLET_INVALID", "ใช้ • แทน ✅"))

    errors.extend(_hook_errors(lines))
    return errors


HOOK_MIN_CHARS = 12
BODY_MIN_LINES = 2
URL_RE = re.compile(r"https?://|shp\.ee|s\.shopee", re.IGNORECASE)


# hook ที่เปิดแบบโฆษณา/บอกชื่อสินค้าตรง ๆ ไม่ใช่สถานการณ์ (ดู rules/caption-hooks.md) — เช็คแค่คำขึ้นต้น
GENERIC_HOOK_PREFIXES = (
    "แนะนำ", "สินค้าใหม่", "สินค้าขายดี", "ขายดี", "มาแล้ว", "ใครกำลังมองหา", "กำลังมองหา",
    "ต้องมี", "โปรโมชัน", "โปรโมชั่น", "ลดราคา", "ของดี", "ราคาพิเศษ",
)

# ประเภท hook (heuristic, ใช้จัดกลุ่มใน hook_report และใส่ใน lint_package result; ไม่ใช่ error)
# ลำดับสำคัญ: ตัวที่เฉพาะกว่ามาก่อน
HOOK_TYPES: tuple[tuple[str, re.Pattern], ...] = (
    ("question", re.compile(r"เคย.{0,30}(ไหม|มั้ย|หรือเปล่า)|[?？]")),
    ("wish_but", re.compile(r"(อยาก|อยากได้|ต้องการ).+(แต่|แต่ไม่|แต่ก็ไม่)")),
    ("contrast", re.compile(r"(แต่|แต่พอ|ก่อนหน้านี้|เมื่อก่อน).+(ตอนนี้|แล้ว|กลับ)|ไม่ต้อง.+(อีกต่อไป|อีกแล้ว)")),
    ("recurring", re.compile(r"(ทุกที|ทุกครั้ง|ทีไร|ทุกวัน|ทุกเช้า|ทุกคืน|ซ้ำ ๆ|ซ้ำๆ|บ่อย ๆ|บ่อยๆ|เรื่อย)")),
    ("moment", re.compile(r"(ตอน|พอ|เช้า|เย็น|ก่อนนอน|หลังเลิกงาน|กลับบ้าน|ตื่น|เปิด.{0,10}ตู้|วันหยุด|สุดสัปดาห์)")),
    ("season", re.compile(r"(หน้าฝน|หน้าร้อน|หน้าหนาว|ฝนตก|อากาศร้อน|ปีใหม่|สงกรานต์|เปิดเทอม|ปิดเทอม)")),
    ("audience", re.compile(r"(บ้านที่มี|คนที่|สายที่|ใครที่|คนมีลูก|คนเลี้ยง|ห้องเช่า|คอนโด|หอพัก)")),
)


SHOPEE_VIDEO_MAX = 150   # Shopee Video: นับเป็น code point รวม hashtag


def lint_shopee_video(caption: str) -> list[str]:
    """caption-shopee-video.txt ; คืนรายการปัญหา ([] = ผ่าน)"""
    text = caption.replace("\r\n", "\n").strip()
    problems = []
    if len(text) > SHOPEE_VIDEO_MAX:
        problems.append(f"ยาว {len(text)} ตัว (เกิน {SHOPEE_VIDEO_MAX})")
    if not re.search(r"#STPPicks(?![\w])", text, re.IGNORECASE):
        problems.append("ไม่มี #STPPicks")
    return problems


def classify_hook(hook: str) -> str:
    """คืนประเภท hook (question/wish_but/contrast/recurring/moment/season/audience/generic/other)"""
    h = (hook or "").strip()
    if h.startswith(GENERIC_HOOK_PREFIXES):
        return "generic"
    for name, rx in HOOK_TYPES:
        if rx.search(h):
            return name
    return "other"


def caption_hook(caption: str) -> str:
    content = [l.strip() for l in caption.splitlines() if l.strip()]
    return content[0] if content else ""


def _hook_errors(lines: list[str]) -> list[tuple[str, str]]:
    """insights 26 พ.ย.-10 ธ.ค.: โพสต์ที่มีแต่ 'พิกัด : ลิงก์' ได้ 0 คลิก, hook เล่าสถานการณ์ได้คลิกมากสุด
    ตรวจแบบ structural เท่านั้น (ไม่รู้ว่าเป็น 'สถานการณ์' จริงไหม — ต้องให้ AI/STP ตัดสิน)"""
    content = [l.strip() for l in lines if l.strip()]
    hook = content[0] if content else ""
    if not hook or hook.startswith(("พิกัด", "#", "•")) or URL_RE.search(hook):
        return [("HOOK_MISSING", "บรรทัดแรกต้องเป็น hook เล่าสถานการณ์ในชีวิตประจำวัน (ห้ามเป็นพิกัด/ลิงก์/hashtag)")]
    errors = []
    if hook.startswith(GENERIC_HOOK_PREFIXES):
        errors.append(("HOOK_GENERIC", f"hook ขึ้นต้นแบบโฆษณา ไม่ใช่สถานการณ์: {hook!r} (ดู rules/caption-hooks.md)"))
    if len(hook) < HOOK_MIN_CHARS:
        errors.append(("HOOK_TOO_SHORT", f"hook สั้นเกินไป (<{HOOK_MIN_CHARS} ตัวอักษร): {hook!r}"))
    body = [l for l in content[1:] if not l.startswith(("พิกัด", "#")) and not URL_RE.search(l)]
    if len(body) < BODY_MIN_LINES:
        errors.append(("BODY_TOO_THIN", f"ต้องมีเนื้อหาอย่างน้อย {BODY_MIN_LINES} บรรทัดนอกจาก hook/พิกัด/hashtag"))
    return errors


BA_LEN_MIN, BA_LEN_MAX = 265, 315   # ความยาวเป้าหมาย v9 (เตือนเท่านั้น ไม่ block)
BA_IMAGE_REFS = ("รูปแรก", "รูปสุดท้าย", "รูปที่ 1", "รูปที่ 4", "ดูรูป")


def lint_ba(caption: str) -> tuple[list[tuple[str, str]], list[str]]:
    """กฎ caption ของ layout ba-v1: hook (บรรทัดแรก) > เนื้อหา > hashtag > พิกัด; ไม่บังคับสูตรเก่า
    ("เลยลอง...ตัวนี้" / "...เดิม ... แต่ ...") — ใช้ได้ แต่ไม่ error ถ้าไม่ใช้; คืน (errors, warnings)"""
    errors: list[tuple[str, str]] = []
    warnings: list[str] = []
    if EMOJI_RE.findall(caption):
        errors.append(("BA_EMOJI", "layout ba-v1 ห้ามมี emoji"))
    if any(ch in caption for ch in ("•", "✨", "✅", "▪")) or any(l.lstrip().startswith(("- ", "* ")) for l in caption.splitlines()):
        errors.append(("BA_BULLET", "layout ba-v1 ห้ามมี bullet / จุดเด่น"))
    paras = [p for p in caption.split("\n\n") if p.strip()]
    refs = [r for r in BA_IMAGE_REFS if r in caption]
    if refs:
        errors.append(("BA_IMAGE_REF", "ห้ามสั่งให้ดูรูป: " + ", ".join(refs)))
    n = len("".join(paras[:-2])) if len(paras) > 2 else 0   # เนื้อหาก่อน hashtag + พิกัด
    if not BA_LEN_MIN <= n <= BA_LEN_MAX:
        warnings.append(f"ความยาวเนื้อหา {n} ตัว (เป้า {BA_LEN_MIN}-{BA_LEN_MAX})")
    return errors, warnings


def _norm_hook(text: str) -> str:
    return "".join(ch for ch in str(text) if ch.isalnum())


def same_hook(a: str, b: str) -> bool:
    """hook เดียวกัน (เทียบเฉพาะตัวอักษร/ตัวเลข; ยอมให้ฝั่งหนึ่งเป็นส่วนหนึ่งของอีกฝั่ง) — ตรงกับ callout_sets.same_hook"""
    x, y = _norm_hook(a), _norm_hook(b)
    return bool(x) and bool(y) and (x in y or y in x)


def hook_mismatch_error(caption: str, hook: str) -> tuple[str, str] | None:
    """caption บรรทัดแรกต้องเป็น hook ที่ล็อกไว้ใน brief.json (ว่าง = ยังไม่ล็อก ข้าม)"""
    if hook and not same_hook(caption_hook(caption), hook):
        return ("HOOK_LINE1_MISMATCH", f"caption บรรทัดแรก {caption_hook(caption)!r} ไม่ตรง hook ใน brief.json {hook!r}")
    return None


def lint_package(pkg: Path, sync: bool = False) -> dict:
    """lint caption.txt ของ package; sync=True เขียน caption เข้า post.json ให้ตรงกัน (เฉพาะเมื่อ lint ผ่าน)"""
    caption_path = pkg / "caption.txt"
    if not caption_path.exists():
        return {"ok": False, "errors": [["CAPTION_MISSING", str(caption_path)]], "synced": False}
    caption = caption_path.read_text(encoding="utf-8").rstrip("\r\n")
    product = json.loads((pkg / "product.json").read_text(encoding="utf-8"))
    link = product.get("affiliate_link")
    lines = caption.splitlines()
    if sync and link and lines and lines[-1].startswith(CTA_PREFIX) and lines[-1] != f"{CTA_PREFIX}{link}":
        # link เปลี่ยน (เช่น ได้ Sub ID link ทีหลัง) -> แก้บรรทัดพิกัดอัตโนมัติ ไม่ต้องให้ AI เขียนใหม่
        lines[-1] = f"{CTA_PREFIX}{link}"
        caption = "\n".join(lines)
        caption_path.write_text(caption + "\n", encoding="utf-8")
    errors = lint_caption(caption, link)
    warnings: list[str] = []
    from scripts.pack_layout import BA_V1, layout_of
    if layout_of(pkg) == BA_V1:
        ba_errors, warnings = lint_ba(caption)
        errors.extend(ba_errors)
        try:
            brief_hook = str(json.loads((pkg / "brief.json").read_text(encoding="utf-8")).get("hook") or "").strip()
        except (OSError, ValueError, AttributeError):
            brief_hook = ""
        mismatch = hook_mismatch_error(caption, brief_hook)
        if mismatch:
            errors.append(mismatch)

    post_path = pkg / "post.json"
    synced = False
    if post_path.exists():
        post = json.loads(post_path.read_text(encoding="utf-8"))
        if post.get("caption") != caption:
            if sync and not errors:
                post["caption"] = caption
                post_path.write_text(json.dumps(post, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                synced = True
            elif not sync:
                errors.append(("CAPTION_MISMATCH", "caption.txt != post.json:caption (ใช้ --sync)"))
    return {"ok": not errors, "errors": [list(e) for e in errors], "warnings": warnings, "synced": synced,
            "hook_type": classify_hook(caption_hook(caption))}
