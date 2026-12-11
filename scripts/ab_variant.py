"""Caption A/B: assign variant (A/B) per post, encode in Sub ID field 5, report clicks by variant."""

import csv
from datetime import date
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / "data" / "ab_state.json"
VARIANTS = ("A", "B")  # caption A/B ของโพสต์รูป (auto-tune ใช้เฉพาะสองตัวนี้)
VIDEO = "V"            # ช่องทาง FB Reels (ไม่ใช่ caption variant) — แยกยอดจากโพสต์รูปใน Conversion report
CHANNELS = VARIANTS + (VIDEO,)
# report display: STPPicks-Type-itemid-FB20261213-A  (field 5 = variant)
_ITEM_RE = re.compile(r"^\d{8,}$")
_SUB_COL = ("sub_id", "sub id", "subid")


def _load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def variant_for_slot(day: date, slot_index: int) -> str:
    """counterbalance: วันเดียวกันมี A และ B อย่างละตัว และสลับตำแหน่งรายวัน
    (slot 12:00 ไม่ใช่ A ตลอด — ไม่งั้นแยกผลของ hook ออกจากผลของเวลาไม่ได้)"""
    return VARIANTS[(day.toordinal() + slot_index) % 2]


def assign_variant(item_id: str, *, day: date | None = None, slot: int | None = None,
                   state_file: Path = STATE_FILE) -> str:
    """ถ้ารู้ day+slot ใช้ variant_for_slot (สลับรายวัน); ไม่รู้ → สลับตามจำนวนที่ assign ไปแล้ว (item เดิมได้เดิม)"""
    state = _load(state_file)
    assigned = state.setdefault("assigned", {})
    key = str(item_id)
    if day is not None and slot is not None:
        assigned[key] = variant_for_slot(day, slot)
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        return assigned[key]
    if key not in assigned:
        counts = Counter(assigned.values())
        assigned[key] = min(VARIANTS, key=lambda v: (counts[v], v))
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return assigned[key]


def record_variant(item_id: str, variant: str, *, state_file: Path = STATE_FILE) -> None:
    """บันทึก variant ที่ฝังใน link แล้ว (link เป็นตัวจริง — ใช้ตอน apply link จาก snippet)"""
    if variant not in VARIANTS:
        return
    state = _load(state_file)
    state.setdefault("assigned", {})[str(item_id)] = variant
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def next_variant(*, state_file: Path = STATE_FILE) -> str:
    """variant ที่ถูกใช้น้อยกว่า (ใช้เป็นจุดเริ่มสลับ A/B ใน snippet)"""
    counts = Counter(_load(state_file).get("assigned", {}).values())
    return min(VARIANTS, key=lambda v: (counts[v], v))


def parse_variant(sub_id: str) -> str | None:
    """ดึง variant จาก Sub_id (field 5); None ถ้าไม่มี (post เดิมก่อนมี A/B)"""
    tokens = (sub_id or "").strip().split("-")
    for i, t in enumerate(tokens):
        if _ITEM_RE.match(t) or re.match(r"^\d{8,}FB\d{8}$", t):
            rest = [x for x in tokens[i + 1:] if x]
            if rest and rest[-1] in CHANNELS and len(rest) >= 2:
                return rest[-1]
            return None
    return None


def video_sub_id(sub_id: str) -> str:
    """Sub ID ของ Reels: ตัด -A/-B/-V ท้ายเดิมออกแล้วต่อ -V (ยังมี item ID + FB<date> ครบ)"""
    tokens = [t for t in (sub_id or "").strip().split("-") if t]
    if tokens and tokens[-1] in CHANNELS and len(tokens) > 1:
        tokens = tokens[:-1]
    return "-".join(tokens + [VIDEO])


def report(csv_dir: Path = ROOT / "click-reports") -> dict[str, dict]:
    """join click-reports/*.csv ตาม variant; dedup ด้วยรหัสคลิก. คืน {variant: {clicks, items}}"""
    seen: set[str] = set()
    out: dict[str, dict] = {}
    for p in sorted(Path(csv_dir).glob("*.csv")):
        with p.open(encoding="utf-8-sig", newline="") as f:
            rd = csv.DictReader(f)
            hdr = rd.fieldnames or []
            col = next((h for h in hdr if h.strip().lower() in _SUB_COL), None)
            if not col:
                continue
            for row in rd:
                cid = (row.get(hdr[0]) or "").strip()
                if cid and cid in seen:
                    continue
                seen.add(cid)
                v = parse_variant(row.get(col, "")) or "none"
                d = out.setdefault(v, {"clicks": 0, "items": set()})
                d["clicks"] += 1
                m = re.search(r"\d{8,}", row.get(col, ""))
                if m:
                    d["items"].add(m.group(0))
    return out


def print_report(csv_dir: Path = ROOT / "click-reports") -> None:
    data = report(csv_dir)
    print("variant  clicks  items  clicks/item")
    for v in sorted(data):
        d = data[v]
        n = len(d["items"]) or 1
        print(f"{v:<8} {d['clicks']:>6} {len(d['items']):>6}  {d['clicks'] / n:>6.1f}")
    print("(none = post เดิมก่อนมี A/B; sample เล็ก อย่าสรุปจนกว่าจะมีหลายสิบ click ต่อ variant)")
