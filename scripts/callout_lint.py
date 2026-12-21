"""
callout_lint — CALLOUT RULE v2 (0 token)

ข้อความบนรูป = บรรยายสิ่งที่เห็นในรูปตรงๆ 4-7 คำ ไม่มีคำเสริม ไม่แต่งปัญหาที่ไม่มีในรูป
Thai ไม่มีช่องว่างคั่นคำ -> ใช้จำนวนตัวอักษรที่มองเห็นเป็นตัวแทน 4-7 คำ (config/callout_words.json)
ส่วนที่ script ตัดสินไม่ได้ (บรรยายตรงกับภาพไหม / แต่งปัญหาไหม) = ตาเทียบกับรูปจริง ตาม manual_checks

Usage: python3 scripts/callout_lint.py <pack> [<pack> ...]    # exit 1 ถ้ามี error
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

CONFIG = Path(__file__).resolve().parent.parent / "config" / "callout_words.json"
MANUAL_CHECKS = (
    "ข้อความบรรยายสิ่งที่เห็นในรูปใบนั้นจริง (ไม่พูดถึงของที่ไม่มีในภาพ)",
    "ไม่แต่งปัญหา/ผลที่ไม่มีในรูป",
    "เรียกสิ่งเดียวกันด้วยคำเดียวทั้ง 4 ใบ",
    "ลูกศรชี้ตรงสิ่งที่พูดถึง ไม่ทับสินค้า/โลโก้",
)


def load_config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def lint_text(text: str, cfg: dict | None = None) -> list[str]:
    cfg = cfg or load_config()
    errors: list[str] = []
    lines = [ln for ln in str(text).split("\n") if ln.strip()]
    visible = "".join(str(text).split())
    if not visible:
        return ["ข้อความว่าง"]
    if len(lines) > cfg["max_lines"]:
        errors.append(f"เกิน {cfg['max_lines']} บรรทัด")
    for ln in lines:
        if len("".join(ln.split())) > cfg["max_line_chars"]:
            errors.append(f"บรรทัด '{ln.strip()}' ยาวเกิน {cfg['max_line_chars']} ตัวอักษร")
    if len(visible) < cfg["min_chars"]:
        errors.append(f"สั้นเกินไป ({len(visible)} ตัว; ต้องการ ~4-7 คำ)")
    elif len(visible) > cfg["max_chars"]:
        errors.append(f"ยาวเกินไป ({len(visible)} ตัว; ต้องการ ~4-7 คำ)")
    for group, label in (("filler", "คำเสริม"), ("overclaim", "overclaim"), ("written_style", "คำเขียน")):
        for w in cfg[group]:
            if w in visible:
                errors.append(f"{label}: '{w}'")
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
