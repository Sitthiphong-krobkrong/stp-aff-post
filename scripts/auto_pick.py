"""
auto_pick — auto-pick พร้อม veto window

flow: daily-shortlist เขียน shortlist-<date>.json (primaries = ตัวที่ระบบเลือกเอง) + veto_deadline
      STP veto ได้ด้วยคำสั่งเดียว (สลับ spare ขึ้นแทน + เพิ่มเข้า config/veto.json)
      หลัง deadline `pipeline.py auto-prepare` จะ prepare เฉพาะ primaries ที่ยังไม่ถูก veto

ไม่แตะเกณฑ์คัดสินค้า — ใช้ผลของ shortlist() ตามเดิม
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Bangkok")
VETO_PATH = Path("config/veto.json")


def now_bkk() -> datetime:
    return datetime.now(TZ)


def stamp_deadline(data: dict, hours: float, now: datetime | None = None) -> dict:
    """ใส่ veto_deadline + status=pending (ถ้ายังไม่เคยประทับ)"""
    data.setdefault("status", "pending")
    data.setdefault("veto_deadline", ((now or now_bkk()) + timedelta(hours=hours)).isoformat(timespec="minutes"))
    return data


def _match(entry: dict, which: str, slot: int) -> bool:
    w = which.strip().lower()
    return w in {str(slot), str(entry.get("item_id")), str(entry.get("product_type", "")).lower()}


def veto(handoff: Path, date: str, which: str, reason: str = "", veto_path: Path | None = None) -> dict:
    """veto primary ของวัน <date> (which = เลขลำดับ 1.. | item_id | product_type)
    → สลับ spare ตัวแรกขึ้นแทน, บันทึกลง veto.json; คืนสรุป {vetoed, replacement}"""
    veto_path = veto_path or VETO_PATH
    f = handoff / f"shortlist-{date}.json"
    if not f.exists():
        raise SystemExit(f"ไม่พบ {f}")
    data = json.loads(f.read_text(encoding="utf-8"))
    if data.get("status") == "prepared":
        raise SystemExit(f"{date} prepare ไปแล้ว — veto ไม่ได้ (ลบ pack ออกก่อน)")
    primaries, spares = data.get("primaries", []), data.get("spares", [])
    hits = [i for i, e in enumerate(primaries) if _match(e, which, i + 1)]
    if len(hits) != 1:
        raise SystemExit(f"veto {date} '{which}': เจอ {len(hits)} รายการ (ต้องเจอ 1) — ใช้เลข 1..{len(primaries)}")
    idx = hits[0]
    gone = primaries.pop(idx)
    new = spares.pop(0) if spares else None
    if new:
        primaries.insert(idx, new)
    data["primaries"], data["spares"] = primaries, spares
    data["insufficient"] = len(primaries) < data.get("count_requested", len(primaries) + (0 if new else 1))
    f.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    v = json.loads(veto_path.read_text(encoding="utf-8")) if veto_path.exists() else {"item_ids": {}, "keywords": []}
    v.setdefault("item_ids", {})[str(gone["item_id"])] = (
        f"{now_bkk():%Y-%m-%d} STP veto: {gone.get('name', '')[:40]} {reason}".strip())
    veto_path.parent.mkdir(parents=True, exist_ok=True)
    veto_path.write_text(json.dumps(v, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"date": date, "vetoed": gone.get("name"), "replacement": (new or {}).get("name")}


def due_files(handoff: Path, now: datetime | None = None, today: str | None = None) -> list[Path]:
    """shortlist ที่ผ่าน veto_deadline แล้ว, ยัง pending, และวันโพสต์ยังไม่ผ่าน"""
    now = now or now_bkk()
    today = today or now.date().isoformat()
    out = []
    for f in sorted(handoff.glob("shortlist-????-??-??.json")) if handoff.exists() else []:
        if f.stem.removeprefix("shortlist-") < today:
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        dl = d.get("veto_deadline")
        if d.get("status", "pending") != "pending" or not dl or not d.get("primaries"):
            continue
        if datetime.fromisoformat(dl) <= now:
            out.append(f)
    return out


def mark_prepared(f: Path) -> None:
    d = json.loads(f.read_text(encoding="utf-8"))
    d["status"] = "prepared"
    f.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def prepare_outcome(handoff_path: Path) -> tuple[bool, str]:
    """อ่าน handoff ที่ prepare เพิ่งเขียน: (ผ่าน?, เหตุผล) — BLOCKED หรือไม่มีลิงก์ที่ matched เลย = ไม่ผ่าน"""
    try:
        h = json.loads(Path(handoff_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, f"handoff unreadable: {exc}"
    if h.get("prepare_status") == "blocked":
        return False, h.get("prepare_blocked_reason") or "blocked"
    products = h.get("products") or []
    passed = [p for p in products if (p.get("affiliate_link_destination_check") or {}).get("matched") is True]
    if not passed:
        return False, "no verified link in handoff"
    return True, ""


def record_attempt(f: Path, ok: bool, reason: str = "", now: datetime | None = None) -> None:
    """เก็บผลที่ลองล่าสุดไว้ใน shortlist (ไม่เปลี่ยน status) — ใช้ debug/ลองใหม่"""
    d = json.loads(f.read_text(encoding="utf-8"))
    d["prepare_attempts"] = int(d.get("prepare_attempts", 0)) + 1
    d["last_prepare_attempt"] = {"at": (now or now_bkk()).isoformat(), "ok": ok, "reason": reason}
    f.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def veto_hint(date: str, primaries: list[dict]) -> list[str]:
    return [f"python3 scripts/pipeline.py veto {date} {i} # {str(e.get('name', ''))[:30]}"
            for i, e in enumerate(primaries, 1)]
