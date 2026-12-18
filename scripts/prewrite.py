"""
prewrite — เขียน caption + brief.json ล่วงหน้าบน cloud แล้วให้ Mac แค่ apply + gen รูป + QA

flow:
    Mac   : pipeline.py prewrite export --out <dir>     # pack ที่ prepare แล้วแต่ยังไม่มี caption/brief
    cloud : AI อ่าน <dir>/<pack>/request.json + ref.jpg แล้วเขียน <dir>/<pack>/result.json
    Mac   : pipeline.py prewrite apply --from <dir>      # lint + validate แล้วเขียน caption.txt / brief.json / image-generation.md

หลักการ:
- ไม่แตะ link/Sub ID/offer — caption ใส่ placeholder {LINK} แล้ว apply แทนด้วย affiliate_link ของ pack
  (ถ้า link เปลี่ยนทีหลัง `lint-caption --sync` แก้บรรทัดพิกัดให้เอง)
- caption เขียน 2 แบบ (A/B) แล้วเลือกตาม ab_variant ใน product.json ตอน apply (variant อาจถูกสลับตอน apply link)
- ไม่ทับ caption/brief ที่มีอยู่ ยกเว้น --force; ทุกอย่างผ่าน caption_lint + validate_brief เดิม (กฎไม่ซ้ำสอง)
- transport (git branch / project files) ไม่ใช่หน้าที่ module นี้ — ทำงานกับ directory เท่านั้น
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.brief import BA_BRIEF_TEMPLATE, BRIEF_TEMPLATE, brief_layout, resolve_room, validate_brief
from scripts.caption_lint import CTA_PREFIX, caption_hook, classify_hook, lint_caption

LINK_PLACEHOLDER = "{LINK}"
REQUEST = "request.json"
RESULT = "result.json"
REF_JPG = "ref.jpg"
PROVENANCE = "prewrite.json"
_REQ_FIELDS = ("item_id", "name", "product_type", "category", "price_range", "shop_name",
               "target_post_date", "target_post_time", "ab_variant", "hook_type_target")

RESULT_TEMPLATE = {
    "item_id": "",
    "captions": {"A": "", "B": ""},  # เต็มรูปแบบตาม Template V1; บรรทัดสุดท้าย = "พิกัดสินค้า: {LINK}"
    "brief": {k: v for k, v in BRIEF_TEMPLATE.items() if k != "room"},
    "notes": "",  # verification_notes / ข้อมูลที่ไม่แน่ใจ (ว่างได้)
}


def _json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _caption_done(pack: Path, product: dict) -> bool:
    p = pack / "caption.txt"
    return p.exists() and bool(p.read_text(encoding="utf-8").strip())


def _brief_done(pack: Path) -> bool:
    return bool(_json(pack / "brief.json").get("product", ""))


def pending_packs(root: Path) -> list[Path]:
    """pack ใน ready-to-post ที่มี product.json + ref-512 แต่ยังขาด caption หรือ brief"""
    out = []
    for f in sorted((root / "ready-to-post").glob("*/product.json")):
        pack = f.parent
        product = _json(f)
        if not (pack / "original" / "ref-512.webp").exists():
            continue
        if not (_caption_done(pack, product) and _brief_done(pack)):
            out.append(pack)
    return out


def _room_info(product_type: str) -> dict:
    from scripts.room_plates import load_config
    room = resolve_room({}, product_type)
    cfg = load_config()
    r = cfg["rooms"].get(room, {})
    return {"room": room, "zones": r.get("zones", []), "never": r.get("never", []) + cfg.get("global_never", []),
            "scene_note": "scene = ตำแหน่งสินค้าใน zone เท่านั้น ห้ามเขียนห้อง/เฟอร์นิเจอร์/แสงใหม่"}


def export_pack(pack: Path, out: Path) -> Path:
    """เขียน request.json (+ ref.jpg) ของ pack ลง out/<pack.name>/"""
    from PIL import Image

    product = _json(pack / "product.json")
    dest = out / pack.name
    dest.mkdir(parents=True, exist_ok=True)
    req = {k: product.get(k) for k in _REQ_FIELDS}
    req["pack"] = pack.name
    req.update(_room_info(product.get("product_type", "")))
    req["needs"] = [n for n, ok in (("caption", _caption_done(pack, product)), ("brief", _brief_done(pack))) if not ok]
    req["result_template"] = RESULT_TEMPLATE
    req["rules"] = ["rules/caption.md", "rules/caption-hooks.md", "rules/image.md",
                    ".claude/skills/stp-affiliate-caption/SKILL.md", ".claude/skills/stp-image-brief/SKILL.md"]
    (dest / REQUEST).write_text(json.dumps(req, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with Image.open(pack / "original" / "ref-512.webp") as im:  # jpg: อ่านง่ายกว่า webp ในทุก client
        im.convert("RGB").save(dest / REF_JPG, "JPEG", quality=88)
    return dest


def export(root: Path, out: Path) -> list[str]:
    return [str(export_pack(p, out)) for p in pending_packs(root)]


def status(root: Path, bundle: Path) -> list[dict]:
    """ต่อ pack ใน bundle: request/result มีหรือยัง + pack ปลายทางยังอยู่ไหม"""
    rows = []
    for req_path in sorted(bundle.glob(f"*/{REQUEST}")):
        d = req_path.parent
        rows.append({"pack": d.name, "result": (d / RESULT).exists(),
                     "pack_exists": (root / "ready-to-post" / d.name).is_dir()})
    return rows


def check_result(result: dict, product: dict) -> list[str]:
    """ตรวจ result.json ของ pack เดียว (ไม่เขียนไฟล์) -> list error"""
    errors: list[str] = []
    if str(result.get("item_id", "")) != str(product.get("item_id", "")):
        errors.append(f"item_id ไม่ตรง pack ({result.get('item_id')!r} != {product.get('item_id')!r})")
    link = product.get("affiliate_link") or ""
    if not link:
        errors.append("product.json ไม่มี affiliate_link — apply ไม่ได้")
    caps = result.get("captions") or {}
    hooks = {}
    for v in ("A", "B"):
        text = str(caps.get(v, "")).strip()
        if not text:
            errors.append(f"captions.{v}: ว่าง")
            continue
        text = text.replace(LINK_PLACEHOLDER, link)
        errors += [f"captions.{v}: {code} {detail}" for code, detail in lint_caption(text, link)]
        hooks[v] = caption_hook(text)
    if len(hooks) == 2:
        if hooks["A"] == hooks["B"]:
            errors.append("captions: hook A กับ B ซ้ำกัน (A/B ต้องต่างกันที่ hook)")
        elif classify_hook(hooks["A"]) == classify_hook(hooks["B"]) != "other":
            errors.append(f"captions: hook A/B เป็น type เดียวกัน ({classify_hook(hooks['A'])}) — rules/caption-hooks.md ให้ใช้ type ต่างกัน")
    layout = brief_layout(result.get("brief") or {}, product)
    brief = {**(BA_BRIEF_TEMPLATE if layout == "ba-v1" else BRIEF_TEMPLATE), **(result.get("brief") or {})}
    errors += [f"brief.{e}" for e in validate_brief(brief, product.get("product_type", ""), layout)]
    return errors


def apply_pack(pack: Path, result: dict, force: bool = False, now: datetime | None = None) -> dict:
    """เขียน caption.txt / brief.json (+ render image-generation.md) ถ้าผ่านทุกการตรวจ"""
    from scripts.brief import render_package
    from scripts.caption_lint import lint_package

    product = _json(pack / "product.json")
    errors = check_result(result, product)
    if errors:
        return {"pack": pack.name, "ok": False, "errors": errors}
    link = product["affiliate_link"]
    variant = product.get("ab_variant") if product.get("ab_variant") in ("A", "B") else "A"
    other = "B" if variant == "A" else "A"
    wrote: list[str] = []
    cap = pack / "caption.txt"
    if force or not _caption_done(pack, product):
        text = str(result["captions"][variant]).replace(LINK_PLACEHOLDER, link).rstrip("\r\n")
        cap.write_text(text + "\n", encoding="utf-8")
        alt = str(result["captions"][other]).replace(LINK_PLACEHOLDER, link).rstrip("\r\n")
        (pack / f"caption.{other}.txt").write_text(alt + "\n", encoding="utf-8")  # เก็บแบบสำรองไว้ A/B ภายหลัง
        wrote.append("caption.txt")
    if force or not _brief_done(pack):
        brief = {**BRIEF_TEMPLATE, **(result.get("brief") or {})}
        (pack / "brief.json").write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        wrote.append("brief.json")
    res: dict = {"pack": pack.name, "ok": True, "errors": [], "wrote": wrote, "variant": variant}
    if "caption.txt" in wrote:
        res["lint"] = lint_package(pack, sync=True)
        res["ok"] = res["lint"]["ok"]
    if "brief.json" in wrote:
        res["render"] = render_package(pack)
        res["ok"] = res["ok"] and res["render"]["ok"]
    stamp = (now or datetime.now(ZoneInfo("Asia/Bangkok"))).isoformat(timespec="minutes")
    (pack / PROVENANCE).write_text(json.dumps(
        {"applied_at": stamp, "variant_used": variant, "wrote": wrote, "notes": result.get("notes", "")},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return res


def apply(root: Path, bundle: Path, force: bool = False) -> list[dict]:
    out, seen_hooks = [], {}
    for rp in sorted(bundle.glob(f"*/{RESULT}")):
        pack = root / "ready-to-post" / rp.parent.name
        if not (pack / "product.json").exists():
            out.append({"pack": rp.parent.name, "ok": False, "errors": ["pack ไม่อยู่ใน ready-to-post"]}); continue
        result = _json(rp)
        # hook ซ้ำข้าม pack ใน batch เดียวกัน
        dup = [v for v in ("A", "B") if (h := caption_hook(str((result.get("captions") or {}).get(v, "")))) and h in seen_hooks
               and seen_hooks[h] != pack.name]
        if dup:
            out.append({"pack": pack.name, "ok": False, "errors": [f"hook {dup} ซ้ำกับ pack อื่นใน batch"]}); continue
        for v in ("A", "B"):
            h = caption_hook(str((result.get("captions") or {}).get(v, "")))
            if h:
                seen_hooks[h] = pack.name
        out.append(apply_pack(pack, result, force=force))
    return out


def run(args) -> int:
    root = Path("output")
    if args.action == "export":
        files = export(root, Path(args.out))
        print(json.dumps({"exported": files}, ensure_ascii=False, indent=2))
        return 0
    if args.action == "status":
        rows = status(root, Path(args.bundle))
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    results = apply(root, Path(args.bundle), force=args.force)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0 if all(r["ok"] for r in results) else 1
