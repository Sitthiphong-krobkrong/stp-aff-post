"""
release_gate — ด่านก่อนทำของที่ย้อนไม่ได้: gen รูป (ต้องมี STP OK คำ) และโพสต์จริง (QA + สต็อก)

    python3 scripts/pipeline.py approve-words  --package <pack> --line "..." x4   # หลัง STP OK คำ
    python3 scripts/pipeline.py approve-images <pack...>                          # หลัง STP OK รูป

- words-ok.json: คำ 4 บรรทัดที่ STP OK; บรรทัดแรกต้องตรง brief.json hook (hook เปลี่ยน = ต้อง OK ใหม่)
- qa-approval.json: sha256 ของรูปที่จะโพสต์จริง; รูปเปลี่ยนหลัง OK = ต้อง OK ใหม่
- สต็อก: ระบบอ่านสดเองไม่ได้ (ต้องใช้ browser ที่ STP login) จึงใช้ product.json offer_live_check
  และบล็อกถ้าเก่ากว่า STOCK_MAX_AGE; ข้ามได้เฉพาะ "เก่า/ไม่มีข้อมูล" ด้วย --accept-stale-stock
  ข้อมูลบอกว่าของหมด ข้ามไม่ได้
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.callout_sets import same_hook

TZ = ZoneInfo("Asia/Bangkok")
STOCK_MAX_AGE = timedelta(hours=24)
WORDS_FILE = "words-ok.json"
QA_FILE = "qa-approval.json"
WORD_LINES = 4


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _hook(pack: Path) -> str:
    return str(_read(pack / "brief.json").get("hook") or "").strip()


def approve_words(pack: Path, lines: list[str]) -> None:
    lines = [l.strip() for l in lines]
    if len(lines) != WORD_LINES or not all(lines):
        raise ValueError(f"ต้องมีคำ {WORD_LINES} บรรทัด (ห้ามว่าง)")
    hook = _hook(pack)
    if hook and not same_hook(lines[0], hook):
        raise ValueError(f"บรรทัดแรกไม่ตรง brief.json hook ({hook!r})")
    _write(pack / WORDS_FILE, {"approved_at": datetime.now(TZ).isoformat(timespec="seconds"), "lines": lines})


def approved_words(pack: Path) -> list[str]:
    """คำ 4 บรรทัดที่ STP OK เรียงตามลำดับรูป; [] = ยังไม่ OK หรือใช้ไม่ได้แล้ว"""
    return [] if words_problem(pack) else [str(x) for x in _read(pack / WORDS_FILE)["lines"]]


def words_problem(pack: Path) -> str:
    """คืน '' = gen รูปได้"""
    lines = _read(pack / WORDS_FILE).get("lines")
    if not isinstance(lines, list) or len(lines) != WORD_LINES:
        return f"ยังไม่มี STP OK คำ: pipeline.py approve-words --package {pack} --line ... (4 ครั้ง)"
    hook = _hook(pack)
    if hook and not same_hook(str(lines[0]), hook):
        return "hook ใน brief.json เปลี่ยนหลัง STP OK คำ ต้อง OK ใหม่"
    return ""


def _posted_images(pack: Path) -> list[Path]:
    from scripts.fb_post import _image_order
    return _image_order(pack)


def approve_images(pack: Path) -> int:
    images = _posted_images(pack)
    if not images:
        raise ValueError(f"ไม่มีรูปใน {pack}/annotated")
    _write(pack / QA_FILE, {"approved_at": datetime.now(TZ).isoformat(timespec="seconds"),
                            "images": {p.name: _sha(p) for p in images}})
    return len(images)


def qa_problem(pack: Path) -> str:
    approved = _read(pack / QA_FILE).get("images")
    if not isinstance(approved, dict) or not approved:
        return f"QA: ยังไม่มีบันทึกว่ารูปผ่าน (หลัง STP OK รูป รัน pipeline.py approve-images {pack})"
    current = {p.name: _sha(p) for p in _posted_images(pack)}
    if current != approved:
        changed = sorted(n for n in set(current) | set(approved) if current.get(n) != approved.get(n))
        return f"QA: รูปเปลี่ยนหลังผ่าน QA ({', '.join(changed)}) ต้อง approve-images ใหม่"
    return ""


def stock_problem(pack: Path, *, accept_stale: bool = False, now: datetime | None = None) -> str:
    now = now or datetime.now(TZ)
    product = _read(pack / "product.json")
    check = product.get("offer_live_check")
    stale = "รัน offer_snippet.py --packs + offer_apply.py ใหม่ (หรือ offer-verify) หรือใส่ --accept-stale-stock"
    if isinstance(check, dict) and check.get("in_stock") is False:
        return "สต็อก: การเช็คล่าสุดบอกว่าของหมด (ข้ามไม่ได้)"
    ok = (isinstance(check, dict) and check.get("in_stock") is True
          and str(check.get("item_id", "")) == str(product.get("item_id", "")))
    age = None
    if ok:
        try:
            age = now - datetime.fromisoformat(str(check.get("checked_at")))
        except (ValueError, TypeError):
            ok = False
    if accept_stale:
        return ""
    if not ok:
        return f"สต็อก: ไม่มีหลักฐานว่ามีของ; {stale}"
    if age > STOCK_MAX_AGE:
        return (f"สต็อก: เช็คล่าสุด {str(check['checked_at'])[:16]} เก่ากว่า "
                f"{STOCK_MAX_AGE.total_seconds() / 3600:.0f} ชม.; {stale}")
    return ""


def live_blockers(pack: Path, kind: str, *, accept_stale: bool = False) -> list[str]:
    """kind = photos | reel; QA รูปใช้เฉพาะโพสต์รูป (คลิป Reel มี QA แยกที่ video_ingest)"""
    found = [qa_problem(pack) if kind == "photos" else "", stock_problem(pack, accept_stale=accept_stale)]
    return [x for x in found if x]
