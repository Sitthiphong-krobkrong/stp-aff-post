"""
callout_lint — CALLOUT RULE v2 (0 token)

ข้อความบนรูป = บรรยายสิ่งที่เห็นในรูปตรงๆ 4-7 คำ ไม่มีคำเสริม ไม่แต่งปัญหาที่ไม่มีในรูป
Thai ไม่มีช่องว่างคั่นคำ -> ใช้จำนวนตัวอักษรที่มองเห็นเป็นตัวแทน 4-7 คำ (config/callout_words.json)
ส่วนที่ script ตัดสินไม่ได้ (บรรยายตรงกับภาพไหม / แต่งปัญหาไหม) = ตาเทียบกับรูปจริง ตาม manual_checks

Usage: python3 scripts/callout_lint.py <pack> [<pack> ...]    # exit 1 ถ้ามี error
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

CONFIG = Path(__file__).resolve().parent.parent / "config" / "callout_words.json"
MANUAL_CHECKS = (
    "ข้อความบรรยายสิ่งที่เห็นในรูปใบนั้นจริง (ไม่พูดถึงของที่ไม่มีในภาพ)",
    "ไม่แต่งปัญหา/ผลที่ไม่มีในรูป",
    "เรียกสิ่งเดียวกันด้วยคำเดียวทั้ง 4 ใบ",
    "ลูกศรชี้ตรงสิ่งที่พูดถึง ไม่ทับสินค้า/โลโก้",
)


# ห้ามระบุราคาเป๊ะ (STP 21 ธ.ค.): ตัวเลข + บาท/฿ หรือ ราคา + ตัวเลข; ใช้ช่วงคร่าวๆ เช่น "หลักร้อย"
PRICE_RE = re.compile(r"\d[\d,.]*\s*(?:บาท|฿|baht|thb)|(?:ราคา|฿)\s*\d", re.IGNORECASE)
HOOK_MIN_CHARS = 12


def visible_len(text: str) -> int:
    """จำนวนตัวอักษรที่กินความกว้างจริง: ไม่นับช่องว่าง และไม่นับสระบน/ล่าง/วรรณยุกต์ไทย (combining mark)
    เช่น 'ยังต้องเช็ดน้ำต่อ' = 17 code point แต่กว้าง 12"""
    return sum(1 for ch in str(text) if not ch.isspace() and unicodedata.category(ch) != "Mn")


def price_errors(text: str) -> list[str]:
    return ["ระบุราคาเป๊ะ (ใช้ช่วงคร่าวๆ เช่น 'หลักร้อย')"] if PRICE_RE.search(str(text)) else []


def lint_hook(hook: str, cfg: dict | None = None) -> list[str]:
    """hook (caption บรรทัดแรก / ฉากรูป 1 / Reel 1.5 วิ): สถานการณ์จริง ไม่ใช่โฆษณา ไม่ overclaim ไม่ระบุราคาเป๊ะ"""
    from scripts.caption_lint import GENERIC_HOOK_PREFIXES
    cfg = cfg or load_config()
    h = str(hook or "").strip()
    errors: list[str] = []
    if len(h) < HOOK_MIN_CHARS:
        errors.append(f"hook สั้นเกินไป (<{HOOK_MIN_CHARS} ตัวอักษร)")
    if h.startswith(GENERIC_HOOK_PREFIXES):
        errors.append("hook ขึ้นต้นแบบโฆษณา ไม่ใช่สถานการณ์")
    errors += price_errors(h)
    errors += [f"overclaim: '{w}'" for w in cfg["overclaim"] if w in h]
    return errors


def load_config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def lint_text(text: str, cfg: dict | None = None) -> list[str]:
    cfg = cfg or load_config()
    errors: list[str] = []
    lines = [ln for ln in str(text).split("\n") if ln.strip()]
    visible = "".join(str(text).split())
    width = visible_len(text)
    if not visible:
        return ["ข้อความว่าง"]
    if len(lines) > cfg["max_lines"]:
        errors.append(f"เกิน {cfg['max_lines']} บรรทัด")
    for ln in lines:
        if visible_len(ln) > cfg["max_line_chars"]:
            errors.append(f"บรรทัด '{ln.strip()}' ยาวเกิน {cfg['max_line_chars']} ตัวอักษร")
    if width < cfg["min_chars"]:
        errors.append(f"สั้นเกินไป ({width} ตัว; ต้องการ ~4-7 คำ)")
    elif width > cfg["max_chars"]:
        errors.append(f"ยาวเกินไป ({width} ตัว; ต้องการ ~4-7 คำ)")
    for group, label in (("filler", "คำเสริม"), ("overclaim", "overclaim"), ("written_style", "คำเขียน")):
        for w in cfg[group]:
            if w in visible:
                errors.append(f"{label}: '{w}'")
    errors += price_errors(text)
    for w in cfg["leading_connector"]:
        if visible.startswith(w):
            errors.append(f"ขึ้นต้นด้วยตัวเชื่อม '{w}' (v2 = บรรยายตรงๆ)")
    return errors


def _load_callouts(pkg: Path) -> dict | None:
    for name, key in (("post.json", "image_callouts"), ("callouts.json", None)):
        f = pkg / name
        if f.exists():
            data = json.loads(f.read_text(encoding="utf-8"))
            got = data.get(key) if key else data
            if isinstance(got, dict) and got:
                return got
    return None


def lint_package(pkg: Path) -> dict:
    from scripts.pack_layout import image_names
    pkg = Path(pkg)
    callouts = _load_callouts(pkg)
    if callouts is None:
        return {"ok": False, "errors": ["ไม่พบ callouts (post.json image_callouts / callouts.json)"], "manual_checks": list(MANUAL_CHECKS)}
    cfg = load_config()
    errors: list[str] = []
    names = image_names(pkg)
    seen: dict[str, str] = {}
    for name in names:
        entries = callouts.get(name)
        if not isinstance(entries, list) or not entries:
            errors.append(f"{name}: ไม่มี callout")
            continue
        text = str(entries[0].get("text", ""))
        errors += [f"{name}: {e}" for e in lint_text(text, cfg)]
        key = "".join(text.split())
        if key in seen:
            errors.append(f"{name}: ข้อความซ้ำกับ {seen[key]}")
        seen[key] = name
    return {"ok": not errors, "errors": errors, "manual_checks": list(MANUAL_CHECKS)}


def main(argv: list[str] | None = None) -> int:
    packs = (argv if argv is not None else sys.argv[1:]) or []
    rc = 0
    for p in packs:
        res = lint_package(Path(p))
        print(json.dumps({"package": p, **res}, ensure_ascii=False, indent=2))
        rc = rc or (0 if res["ok"] else 1)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
