"""
callout_sets — เสนอ callout 3 ชุดเต็ม (A/B/C) ในขั้นเดียว + วางลูกศรอัตโนมัติ (docs/plans/optimize-pack-flow.md P3)

ขั้นเดียวของ Claude: เขียน <pack>/callout-options.json (กฎ callout v2 + rules/hook-callout-guide.md ข้อ 8)
    {"recommended": "A", "recommended_reason": "...",
     "A": {"hook": "...", "rule0": "ปัญหา > ฟีเจอร์ > ผล", "score": {"0": true, ..., "4": true},
           "1-problem.png": {"text": "แดดส่องโดน\\nพื้นกับโซฟา"}, "2-product.png": {...}, ...}, "B": {...}, "C": {...}}
    (ใส่ "target": [tx, ty] และ "avoid": [[x0,y0,x1,y1],...] ต่อรูปได้; ไม่ใส่ = script หาเอง
    ถ้ารูป 2-4 ไม่ align กับใบ 1 (เปลี่ยนเกือบทั้งภาพ) ต้องใส่ target เอง ไม่งั้น lint error)

script (0 token):
    python3 scripts/callout_sets.py --package <dir>           # lint ทุกชุด + วางลูกศรอัตโนมัติ + callout-sets-preview.png (3 แถว x 4 ใบ)
    python3 scripts/callout_sets.py --package <dir> --apply B  # STP เลือก B -> เขียน post.json image_callouts + overlay -> annotated/

การวางลูกศร: ปลายลูกศร = จุดกลางของส่วนที่เปลี่ยนจากใบ 1 (สินค้า/มือ) ใบ 1 = จุดสว่างสุด; ข้อความวางนอก
กล่อง avoid (ส่วนที่เปลี่ยน = สินค้า/มือ) บนพื้นที่เรียบ
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.callout_lint import lint_hook, lint_text, load_config
from scripts.overlay import CalloutPlacementError
from scripts.pack_layout import gen_dir, image_names
from scripts.pre_qa import changed_region

OPTIONS = "callout-options.json"
PREVIEW = "callout-sets-preview.png"
_PAD = 0.04
META_KEYS = ("recommended", "recommended_reason")   # key ระดับบนที่ไม่ใช่ชุด
SET_META = ("hook", "rule0", "score")               # key ในชุดที่ไม่ใช่รูป
CHECK_KEYS = ("0", "1", "2", "3", "4")              # checklist ใน rules/hook-callout-guide.md ข้อ 6 (ต้องครบ)


def _sets(options: dict) -> dict:
    return {k: v for k, v in options.items() if k not in META_KEYS and isinstance(v, dict)}


def _norm(text: str) -> str:
    return "".join(ch for ch in str(text) if ch.isalnum())


def brief_hook(pkg: Path) -> str:
    f = pkg / "brief.json"
    if not f.exists():
        return ""
    return str(json.loads(f.read_text(encoding="utf-8")).get("hook", "")).strip()


def caption_first_line(pkg: Path) -> str:
    f = pkg / "caption.txt"
    if not f.exists():
        return ""
    return next((ln.strip() for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()), "")


def same_hook(a: str, b: str) -> bool:
    x, y = _norm(a), _norm(b)
    return bool(x) and bool(y) and (x in y or y in x)


def check_set_meta(entries: dict, is_recommended: bool, pkg_hook: str, cap_line: str) -> list[str]:
    """rule 0 + checklist 0-4 + hook (guide ข้อ 5-6): hook ต้องผ่าน lint; ชุดแนะนำต้องตรง brief hook และ caption บรรทัดแรก"""
    errors: list[str] = []
    hook = str(entries.get("hook", "")).strip()
    if not hook:
        errors.append("hook: ไม่มี")
    else:
        errors += [f"hook: {m}" for m in lint_hook(hook)]
        if is_recommended and pkg_hook and not same_hook(hook, pkg_hook):
            errors.append(f"hook: ชุดแนะนำต้องตรง brief.json hook ({pkg_hook!r})")
        if is_recommended and cap_line and not same_hook(hook, cap_line):
            errors.append(f"hook: caption บรรทัดแรกไม่ใช้ hook เดียวกัน ({cap_line!r})")
    if len(str(entries.get("rule0", "")).strip()) < 8:
        errors.append("rule0: ต้องเขียนสาย ปัญหา > ฟีเจอร์ > ผล ว่าสินค้าแก้ปัญหายังไง")
    score = entries.get("score")
    if not isinstance(score, dict) or any(score.get(k) is not True for k in CHECK_KEYS):
        errors.append("score: checklist ข้อ 0-4 ต้องผ่านครบ (true) ไม่ผ่าน = เขียนใหม่")
    return errors


def _bright_spot(path: Path, n: int = 48) -> tuple[float, float]:
    """จุดสว่างสุดของภาพ (normalized) ใช้เป็นเป้าลูกศรของใบ 1 ที่ยังไม่มีสินค้า (เช่น จุดแดดส่อง)"""
    with Image.open(path) as im:
        g = im.convert("L").resize((n, n)).filter(ImageFilter.GaussianBlur(2))
    px = list(g.getdata())
    top = sorted(range(len(px)), key=lambda i: px[i], reverse=True)[: max(4, n * n // 40)]
    return (sum(i % n for i in top) / len(top) + 0.5) / n, (sum(i // n for i in top) / len(top) + 0.5) / n


def plan_target(gen: Path, names: tuple[str, ...], name: str) -> tuple[tuple[float, float], list[list[float]]]:
    """(เป้า tx,ty, กล่อง avoid) ของใบ name: ใบ 2-4 = ส่วนที่เปลี่ยนจากใบ 1; ใบ 1 = จุดสว่างสุด; ไม่มีส่วนที่เปลี่ยน = กลางภาพ"""
    base = gen / names[0]
    if name == names[0]:
        return _bright_spot(base), []
    ch = changed_region(base, gen / name)
    if not ch["points"]:
        return (0.5, 0.5), [[0.3, 0.3, 0.7, 0.7]]
    x0, y0, x1, y1 = ch["bbox"]
    box = [max(0.0, x0 - _PAD), max(0.0, y0 - _PAD), min(1.0, x1 + _PAD), min(1.0, y1 + _PAD)]
    # เป้า = จุดกลางของส่วนที่เปลี่ยนจริง (ไม่ใช่กลาง bbox) ให้ปลายลูกศรอยู่บนสินค้า/มือ
    tx = sum(p[0] for p in ch["points"]) / len(ch["points"])
    ty = sum(p[1] for p in ch["points"]) / len(ch["points"])
    return (tx, ty), [box]


MAX_DIFF_AREA = 0.6   # ส่วนที่เปลี่ยนกินเกินนี้ของภาพ = รูปไม่ align กับใบ 1 (กล้อง/เฟรมขยับ) จุดกลางไม่มีความหมาย


def diff_unreliable(gen: Path, names: tuple[str, ...], name: str) -> bool:
    """True ถ้า diff เทียบใบ 1 กว้างเกิน MAX_DIFF_AREA (ลูกศรอัตโนมัติจะชี้กลางภาพ = ผิด) -> ต้องใส่ target เอง"""
    if name == names[0]:
        return False
    ch = changed_region(gen / names[0], gen / name)
    if not ch["points"]:
        return False
    x0, y0, x1, y1 = ch["bbox"]
    return (x1 - x0) * (y1 - y0) > MAX_DIFF_AREA


def build_set(pkg: Path, entries: dict, meta: bool = False, is_recommended: bool = False) -> tuple[dict, list[str]]:
    """callouts map {image: [callout dict]} พร้อม tx/ty/avoid อัตโนมัติ + รายการ lint error ของชุดนี้"""
    gen, names, cfg = gen_dir(pkg), image_names(pkg), load_config()
    out: dict[str, list[dict]] = {}
    errors: list[str] = []
    seen: dict[str, str] = {}
    if meta:
        errors += check_set_meta(entries, is_recommended, brief_hook(pkg), caption_first_line(pkg))
    for name in names:
        e = entries.get(name)
        if not isinstance(e, dict) or not str(e.get("text", "")).strip():
            errors.append(f"{name}: ไม่มี text")
            continue
        text = str(e["text"])
        errors += [f"{name}: {m}" for m in lint_text(text, cfg)]
        key = "".join(text.split())
        if key in seen:
            errors.append(f"{name}: ข้อความซ้ำกับ {seen[key]}")
        seen[key] = name
        (tx, ty), avoid = plan_target(gen, names, name)
        explicit = isinstance(e.get("target"), (list, tuple)) and len(e["target"]) == 2
        if explicit:
            tx, ty = float(e["target"][0]), float(e["target"][1])
        if isinstance(e.get("avoid"), list):   # กล่อง [x0,y0,x1,y1] 0..1 ที่ข้อความห้ามทับ (สินค้า/ทีวี/มือ); แทนค่าอัตโนมัติ
            avoid = [[float(v) for v in b] for b in e["avoid"] if isinstance(b, (list, tuple)) and len(b) == 4]
        elif diff_unreliable(gen, names, name):
            avoid = []
            if not explicit:
                errors.append(f"{name}: รูปเปลี่ยนเกือบทั้งภาพเทียบใบ 1 ลูกศรอัตโนมัติไม่น่าเชื่อถือ ใส่ \"target\": [tx,ty] (และ \"avoid\" ถ้าต้องกัน) เอง")
        out[name] = [{"text": text, "style": "arrow", "tx": round(tx, 3), "ty": round(ty, 3), "auto": True,
                      "avoid": [[round(v, 3) for v in b] for b in avoid]}]
    return out, errors


def _render_set(pkg: Path, callouts: dict, dst: Path) -> list[Path]:
    from scripts.overlay import overlay_callouts
    dst.mkdir(parents=True, exist_ok=True)
    gen = gen_dir(pkg)
    return [overlay_callouts(gen / n, c, dst / n) for n, c in callouts.items()]   # CalloutPlacementError ให้ caller จับ


def make_options_preview(pkg: Path, tmp: Path | None = None, cell: int = 320) -> dict:
    """lint + render ทุกชุดใน callout-options.json -> callout-sets-preview.png; คืน {set: {ok, errors}}"""
    import tempfile
    options = json.loads((pkg / OPTIONS).read_text(encoding="utf-8"))
    names = image_names(pkg)
    result: dict[str, dict] = {}
    rows: list[list[Path]] = []
    rec = options.get("recommended")
    sets = _sets(options)
    if rec not in sets:
        result["recommended"] = {"ok": False, "errors": [f"recommended: ต้องระบุชุดที่แนะนำ 1 ชุด (A/B/C) พบ {rec!r}"]}
    with tempfile.TemporaryDirectory() as td:
        for label, entries in sets.items():
            callouts, errors = build_set(pkg, entries, meta=True, is_recommended=(label == rec))
            result[label] = {"ok": not errors, "errors": errors}
            paths: list[Path] = []
            if len(callouts) == len(names):
                try:
                    paths = _render_set(pkg, callouts, Path(td) / label)
                except CalloutPlacementError as e:
                    errors.append(str(e))
                    result[label] = {"ok": False, "errors": errors}
            rows.append(paths)
        sheet = Image.new("RGB", (cell * len(names), cell * len(rows)), "white")
        for r, paths in enumerate(rows):
            for c, p in enumerate(paths):
                with Image.open(p) as im:
                    sheet.paste(im.convert("RGB").resize((cell, cell)), (c * cell, r * cell))
        sheet.save(pkg / PREVIEW)
    return result


def apply_set(pkg: Path, label: str) -> dict:
    """เลือกชุด -> post.json image_callouts (วางข้อความอัตโนมัติแล้วเก็บ x/y จริง) + overlay -> annotated/"""
    from PIL import ImageFont  # noqa: F401  (overlay โหลดฟอนต์เอง)

    from scripts import overlay
    options = json.loads((pkg / OPTIONS).read_text(encoding="utf-8"))
    sets = _sets(options)
    if label not in sets:
        return {"ok": False, "errors": [f"ไม่มีชุด {label} (มี {list(sets)})"]}
    # ชุดที่ STP เลือก: hook ต้องผ่าน lint + caption บรรทัดแรกต้องใช้ hook เดียวกัน (hook เดียวทั้ง caption/callout 1/Reel)
    callouts, errors = build_set(pkg, sets[label], meta=True, is_recommended=True)
    if errors:
        return {"ok": False, "errors": errors}
    gen = gen_dir(pkg)
    try:
        for name, items in callouts.items():
            with Image.open(gen / name) as im:
                w, h = im.size
                font = overlay._find_arrow_font(int(min(w, h) * 0.056))
                for c in items:
                    avoid = [(a[0] * w, a[1] * h, a[2] * w, a[3] * h) for a in c.get("avoid") or []]
                    cx, cy = overlay.auto_place_text(im.convert("RGBA"), c["text"], int(c["tx"] * w), int(c["ty"] * h), font, avoid or None)
                    c["x"], c["y"] = round(cx / w, 3), round(cy / h, 3)
                    c.pop("auto", None)
                    c.pop("avoid", None)
    except CalloutPlacementError as e:
        return {"ok": False, "errors": [f"{name}: {e}"]}
    post_path = pkg / "post.json"
    post = json.loads(post_path.read_text(encoding="utf-8")) if post_path.exists() else {}
    post["image_callouts"] = callouts
    post["hook"] = str(sets[label].get("hook", "")).strip()   # Reel 1.5 วิแรกใช้ hook เดียวกัน
    post_path.write_text(json.dumps(post, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    overlay.overlay_package(pkg, callouts)
    return {"ok": True, "errors": [], "set": label, "annotated": str(pkg / "annotated")}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--package", required=True)
    ap.add_argument("--apply", metavar="SET", help="ชุดที่ STP เลือก (A/B/C)")
    args = ap.parse_args(argv)
    pkg = Path(args.package)
    if not (pkg / OPTIONS).exists():
        print(json.dumps({"ok": False, "errors": [f"ไม่พบ {pkg / OPTIONS}"]}, ensure_ascii=False))
        return 1
    if args.apply:
        res = apply_set(pkg, args.apply)
    else:
        sets = make_options_preview(pkg)
        res = {"ok": all(s["ok"] for s in sets.values()), "sets": sets, "preview": str(pkg / PREVIEW)}
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
