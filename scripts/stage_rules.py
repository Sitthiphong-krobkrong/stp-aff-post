"""
stage_rules — โหลดกฎเฉพาะ stage + brief template + check-pack (0 AI tokens, ไม่แตะ gate ใด ๆ)

Usage:
    python3 scripts/pipeline.py rules --list
    python3 scripts/pipeline.py rules caption          # core + rules/caption.md + hooks + skill (ตัด frontmatter)
    python3 scripts/pipeline.py brief-context --package <dir>   # ข้อมูลสั้น ๆ + โครง brief.json ที่ต้องเติม
    python3 scripts/pipeline.py check-pack --package <dir> ...  # lint caption + validate brief ในคำสั่งเดียว (อ่านอย่างเดียว)
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# stage -> ไฟล์ที่ต้องอ่านเพิ่มจาก rules/core.md (แก้ที่นี่ที่เดียว; RULES.md อ้างถึง)
STAGES: dict[str, tuple[str, ...]] = {
    "select": ("rules/select.md",),
    "caption": ("rules/caption.md", "rules/caption-hooks.md", "rules/hook-callout-guide.md", ".claude/skills/stp-affiliate-caption/SKILL.md"),
    "brief": ("rules/image.md", "rules/hook-callout-guide.md", "rules/hook-callout-examples.md", ".claude/skills/stp-image-brief/SKILL.md"),
    "qa": ("rules/qa-package.md", "rules/hook-callout-guide.md", "rules/hook-callout-examples.md", ".claude/skills/stp-qa-review/SKILL.md"),
    "schedule": ("rules/lifecycle.md",),
    "video": ("rules/video.md",),
    "files": ("rules/files.md",),
}
ALIASES = {"image": "brief", "report": "schedule", "publish": "schedule", "sourcing": "select"}
CORE = "rules/core.md"
_FRONT_RE = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)


def _read(rel: str, root: Path) -> str:
    text = (root / rel).read_text(encoding="utf-8")
    return _FRONT_RE.sub("", text).strip()


def resolve_stage(name: str) -> str:
    key = ALIASES.get(name, name)
    if key not in STAGES:
        raise KeyError(f"stage ไม่รู้จัก: {name!r} (มี {sorted(STAGES) + sorted(ALIASES)})")
    return key


def bundle(stage: str, root: Path = ROOT) -> str:
    key = resolve_stage(stage)
    parts = [f"<!-- {rel} -->\n{_read(rel, root)}" for rel in (CORE, *STAGES[key])]
    return "\n\n".join(parts) + "\n"


def sizes(root: Path = ROOT) -> dict[str, dict]:
    """ขนาดต่อ stage (ตัวอักษร) — ประมาณ token ไทย ~ chars/2 (หยาบ ใช้เทียบกันเท่านั้น)"""
    out = {}
    for key, files in STAGES.items():
        chars = len(bundle(key, root))
        out[key] = {"files": [CORE, *files], "chars": chars, "approx_tokens": chars // 2}
    return out


def brief_context(pkg: Path) -> dict:
    """ข้อมูลที่ AI ต้องใช้เติม brief.json ในที่เดียว: สินค้า + room zones/never + โครงที่ต้องเติม"""
    from scripts.brief import BRIEF_TEMPLATE, resolve_room
    from scripts.room_plates import load_config, never_list
    product = json.loads((pkg / "product.json").read_text(encoding="utf-8"))
    brief_path = pkg / "brief.json"
    brief = json.loads(brief_path.read_text(encoding="utf-8")) if brief_path.exists() else dict(BRIEF_TEMPLATE)
    room = resolve_room(brief, product.get("product_type", ""))
    cfg = load_config()["rooms"].get(room, {})
    return {
        "package": str(pkg),
        "ref_image": "original/ref-512.webp (เปิดดูก่อนเติม)",
        "product": {k: product.get(k) for k in ("product_name", "name", "product_type", "price_range", "item_id") if product.get(k)},
        "room": room,
        "room_zones": cfg.get("zones", []),
        "room_never": never_list(room) if room else [],
        "fill": {
            "language": "EN สั้น เฉพาะสิ่งที่ต่างกันต่อสินค้า; ห้ามบรรยายห้อง/แสง; ห้ามบังคับขนาดเป็น %",
            "product": "รูปร่าง/สี/วัสดุ/แบรนด์ ที่เห็นใน ref",
            "scene": "ตำแหน่งสินค้าใน room (เลือกจาก room_zones)",
            "grounding": "สินค้าวางบนอะไร",
            "shots.hero": "medium shot สินค้าเต็มตัว พร้อมใช้งาน",
            "shots.close_up": "รายละเอียดวัสดุ/โลโก้/กลไก (ไม่ต้องเห็นเฟอร์นิเจอร์)",
            "shots.wide_angle": "เห็นฉากรอบข้าง ประเมิน scale",
            "shots.context": "hand/forearm ทำ action จริงตามวิธีใช้ ห้ามเห็นหน้า",
            "is_electric": "true ต้องมี cord_exit + cord_route",
            "storage_after_state": "สินค้าเก็บของ: ของ 2-4 ชิ้นใน hero",
        },
        "current_brief": brief,
        "next": f"แก้ {brief_path} แล้วรัน: python3 scripts/pipeline.py render-brief --package {pkg}",
    }


def check_pack(pkg: Path) -> dict:
    """ตรวจ caption (ไม่ sync) + brief (validate) ในคำสั่งเดียว; อ่านอย่างเดียว ใช้ฟังก์ชันเดียวกับ gate เดิม"""
    from scripts.brief import brief_layout, validate_brief
    from scripts.caption_lint import lint_package
    result: dict = {"package": str(pkg), "caption": lint_package(pkg, sync=False)}
    brief_path = pkg / "brief.json"
    if brief_path.exists():
        product = json.loads((pkg / "product.json").read_text(encoding="utf-8"))
        brief = json.loads(brief_path.read_text(encoding="utf-8"))
        errs = validate_brief(brief, product.get("product_type", ""), brief_layout(brief, product))
        result["brief"] = {"ok": not errs, "errors": errs}
    else:
        result["brief"] = {"ok": False, "errors": ["ไม่พบ brief.json"]}
    result["ok"] = result["caption"]["ok"] and result["brief"]["ok"]
    from scripts.pack_layout import BA_V1, layout_of
    if layout_of(pkg) == BA_V1 and ((pkg / "post.json").exists() or (pkg / "callouts.json").exists()):
        from scripts.callout_lint import lint_package as lint_callouts
        co = lint_callouts(pkg)
        if co["errors"] != ["ไม่พบ callouts (post.json image_callouts / callouts.json)"]:
            result["callouts"] = co
            result["ok"] = result["ok"] and co["ok"]
    return result
