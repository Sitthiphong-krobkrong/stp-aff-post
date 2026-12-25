"""auto_tune — เสนอ (propose) ปรับ hook-type mix + slot ที่ดีกว่า จากข้อมูลจริง; apply ต้อง STP สั่งเอง

หลักการ (อ่านแบบ conservative):
- metric = click ต่อ view (views จาก FB insights cache, click = เฉพาะ "real" ตาม weekly_report.classify_click)
- แต่ละ arm (hook type / slot) ต้องมีข้อมูลพอก่อนถึงจะถูกนำมาเทียบ: MIN_POSTS / MIN_VIEWS / MIN_CLICKS
- ใช้ beta-binomial: posterior ของ rate = Beta(1+click, 1+views-click) แล้ว Monte Carlo หา P(arm นี้ดีกว่า)
- เสนอเปลี่ยนก็ต่อเมื่อ  P(ชนะทุก arm อื่น) >= P_WIN  และ lift ต่ออันดับสอง >= MIN_LIFT
  และผลยังชนะเมื่อตัดโพสต์ที่คลิกสูงสุดของ arm ชนะออก (กัน outlier โพสต์เดียวลากทั้ง arm)
- ขยับ weight ทีละไม่เกิน MAX_STEP ต่อรอบ + ทุก arm ต้องมี weight >= EXPLORE_FLOOR (ไม่ทุ่มทาง 100%)
- ไม่แตะ product selection criteria เด็ดขาด (ไฟล์นี้ไม่ import/แก้ gate ใดๆ)

ไฟล์:
- config/tune_active.json   ค่าที่ใช้อยู่ (pack prep อ่าน)
- data/tune_pending.json    ข้อเสนอล่าสุด (ยังไม่มีผลจริง)
- data/tune_history.jsonl   ประวัติ apply/revert (ใช้ย้อนกลับ)

Usage:  python3 scripts/pipeline.py tune [show|propose|apply|revert]
"""

from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Bangkok")
ROOT = Path(__file__).resolve().parent.parent
ACTIVE = ROOT / "config" / "tune_active.json"
PENDING = ROOT / "data" / "tune_pending.json"
HISTORY = ROOT / "data" / "tune_history.jsonl"

MIN_POSTS = 6        # โพสต์ต่อ arm
MIN_VIEWS = 1000     # views รวมต่อ arm
MIN_CLICKS = 10      # คลิก (คนอื่น) รวมต่อ arm
P_WIN = 0.90         # P(arm ชนะทุก arm อื่น) ขั้นต่ำ
MIN_LIFT = 0.25      # rate ต้องสูงกว่าอันดับสอง >= 25% (relative)
MAX_STEP = 0.10      # weight ขยับได้ไม่เกิน 10 จุดต่อรอบ
EXPLORE_FLOOR = 0.10  # ทุก arm ต้องเหลือ weight อย่างน้อย 10%
DRAWS = 4000
SLOTS = ("12:00", "19:30")


def _read(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def classify_hook_type(hook: str) -> str:
    """ใช้ classify_hook จาก caption_lint (branch hook-analysis) ถ้ามี; ไม่มี -> 'unclassified' (จะไม่ถูก tune)"""
    try:
        from scripts.caption_lint import classify_hook  # type: ignore[attr-defined]
    except ImportError:
        return "unclassified"
    r = classify_hook(hook)
    if isinstance(r, (tuple, list)):
        r = r[0] if r else None
    r = getattr(r, "name", r)
    return str(r) if r else "unclassified"


def collect(root: Path = ROOT, now: datetime | None = None, days: int = 60) -> list[dict]:
    """posts + views + real clicks ต่อโพสต์ (ใช้ logic เดียวกับ weekly_report)"""
    from datetime import timedelta

    from scripts import weekly_report as wr
    now = now or datetime.now(TZ)
    posts = wr.load_posts(root, now, days)
    clicks = wr.load_clicks(root / "click-reports", now - timedelta(days=days))
    self_ranges = _read(root / "data" / "self_clicks.json").get("ranges", [])
    when = {p["item_id"]: p["when"] for p in posts if p["item_id"]}
    coverage = wr.click_coverage(root / "click-reports")
    # โพสต์ที่ไม่มี click report ครอบคลุม = ไม่รู้ยอดคลิก ห้ามนับเป็น 0
    posts = [p for p in posts if wr.is_covered(p["when"], coverage)]
    for c in clicks:
        c["kind"] = wr.classify_click(c, when.get(c["item_id"]), self_ranges)
    ins = _read(root / "data" / "fb_insights.json")
    out = []
    for p in posts:
        views = (ins.get(p["fb_id"] or "") or {}).get("views")
        if views is None:
            continue  # ไม่มี views = ไม่รู้ denominator ไม่เดา
        real = sum(1 for c in clicks if c["item_id"] == p["item_id"] and c["kind"] == "real" and c.get("variant") != "V")  # -V (Reels) ไม่เข้า auto-tune if p["item_id"] else 0
        out.append({"folder": p["folder"], "slot": p["slot"], "views": int(views), "clicks": real,
                    "hook_type": classify_hook_type(p.get("hook_full") or p["hook"])})
    return out


def _agg(posts: list[dict], key: str) -> dict[str, dict]:
    arms: dict[str, dict] = {}
    for p in posts:
        a = arms.setdefault(p[key], {"posts": 0, "views": 0, "clicks": 0, "per_post": []})
        a["posts"] += 1
        a["views"] += p["views"]
        a["clicks"] += p["clicks"]
        a["per_post"].append((p["clicks"], p["views"]))
    return arms


def _eligible(a: dict) -> bool:
    return a["posts"] >= MIN_POSTS and a["views"] >= MIN_VIEWS and a["clicks"] >= MIN_CLICKS


def _rate(c: int, v: int) -> float:
    return c / v if v else 0.0


def p_best(arms: dict[str, dict], seed: int = 7) -> dict[str, float]:
    """P(arm i มี rate สูงสุด) จาก Beta posterior (prior Beta(1,1)); seed คงที่ -> ผลซ้ำได้"""
    rng = random.Random(seed)
    wins = dict.fromkeys(arms, 0)
    for _ in range(DRAWS):
        draw = {k: rng.betavariate(1 + a["clicks"], 1 + max(a["views"] - a["clicks"], 0)) for k, a in arms.items()}
        wins[max(draw, key=draw.get)] += 1
    return {k: w / DRAWS for k, w in wins.items()}


def pick_winner(posts: list[dict], key: str) -> dict:
    """คืน {winner|None, reason, table}; winner ผ่านเงื่อนไขทั้งหมดเท่านั้น"""
    arms = _agg(posts, key)
    table = {k: {"posts": a["posts"], "views": a["views"], "clicks": a["clicks"],
                 "rate": round(_rate(a["clicks"], a["views"]), 5), "eligible": _eligible(a)} for k, a in arms.items()}
    elig = {k: a for k, a in arms.items() if _eligible(a)}
    if len(elig) < 2:
        return {"winner": None, "reason": f"มี arm ที่ข้อมูลพอ {len(elig)} (ต้อง >=2: โพสต์>={MIN_POSTS}, views>={MIN_VIEWS}, คลิก>={MIN_CLICKS})",
                "table": table}
    pb = p_best(elig)
    for k, arm in table.items():
        arm["p_best"] = round(pb.get(k, 0.0), 3)
    w = max(pb, key=pb.get)
    runner = max((k for k in elig if k != w), key=lambda k: _rate(elig[k]["clicks"], elig[k]["views"]))
    rw, rr = _rate(elig[w]["clicks"], elig[w]["views"]), _rate(elig[runner]["clicks"], elig[runner]["views"])
    lift = (rw / rr - 1) if rr else float("inf")
    table[w]["lift_vs_second"] = None if lift == float("inf") else round(lift, 3)
    if pb[w] < P_WIN:
        return {"winner": None, "reason": f"{w} P(ดีที่สุด)={pb[w]:.0%} < {P_WIN:.0%} ยังไม่ชัด", "table": table}
    if lift < MIN_LIFT:
        return {"winner": None, "reason": f"{w} lift {lift:.0%} < {MIN_LIFT:.0%} ต่างน้อยเกินไป", "table": table}
    # robustness: ตัดโพสต์ที่คลิกสูงสุดของ arm ชนะ แล้วต้องยังนำอันดับสองอยู่
    pp = sorted(elig[w]["per_post"], reverse=True)[1:]
    rw2 = _rate(sum(c for c, _ in pp), sum(v for _, v in pp))
    if rw2 <= rr:
        return {"winner": None, "reason": f"{w} ชนะเพราะโพสต์เดียว (ตัดออกแล้วไม่นำ) ไม่เชื่อ", "table": table}
    return {"winner": w, "reason": f"{w} P(ดีที่สุด)={pb[w]:.0%}, lift {lift:.0%}", "table": table}


def _normalize(w: dict[str, float]) -> dict[str, float]:
    t = sum(w.values()) or 1.0
    return {k: round(v / t, 4) for k, v in w.items()}


def shift_weights(cur: dict[str, float], winner: str) -> dict[str, float]:
    """ย้าย weight เข้า winner สูงสุด MAX_STEP; ตัวอื่นลดตามสัดส่วนแต่ไม่ต่ำกว่า EXPLORE_FLOOR; ผลรวม=1"""
    cur = _normalize(cur)
    others = [k for k in cur if k != winner]
    room = sum(max(cur[k] - EXPLORE_FLOOR, 0.0) for k in others)
    move = min(MAX_STEP, room, 1.0 - EXPLORE_FLOOR * len(others) - cur[winner]) if others else 0.0
    move = max(move, 0.0)
    new = dict(cur)
    new[winner] = cur[winner] + move
    for k in others:
        share = max(cur[k] - EXPLORE_FLOOR, 0.0) / room if room else 0.0
        new[k] = cur[k] - move * share
    return _normalize(new)


def current_active() -> dict:
    a = _read(ACTIVE)
    return a if a else {"rev": 0, "hook_mix": {}, "slot_best": None}


def propose(posts: list[dict], active: dict | None = None) -> dict:
    active = active if active is not None else current_active()
    hook = pick_winner([p for p in posts if p["hook_type"] != "unclassified"], "hook_type")
    slot = pick_winner(posts, "slot")
    types = sorted({p["hook_type"] for p in posts if p["hook_type"] != "unclassified"} | set(active.get("hook_mix", {})))
    cur_mix = dict(active.get("hook_mix") or {}) or {t: 1 / len(types) for t in types}
    for t in types:
        cur_mix.setdefault(t, EXPLORE_FLOOR)
    new_mix = shift_weights(cur_mix, hook["winner"]) if hook["winner"] else _normalize(cur_mix)
    new_slot = slot["winner"] if slot["winner"] in SLOTS else active.get("slot_best")
    changed = (new_mix != _normalize(active.get("hook_mix") or new_mix) and bool(hook["winner"])) or new_slot != active.get("slot_best")
    prop = {"base_rev": active.get("rev", 0), "created": datetime.now(TZ).isoformat(timespec="seconds"),
            "hook_mix": new_mix, "slot_best": new_slot, "changed": changed,
            "evidence": {"hook": hook, "slot": slot}, "n_posts": len(posts)}
    prop["id"] = hashlib.sha1(json.dumps([prop["base_rev"], new_mix, new_slot], sort_keys=True).encode()).hexdigest()[:8]
    return prop


def save_pending(prop: dict, path: Path = PENDING) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(prop, ensure_ascii=False, indent=2), encoding="utf-8")


def _log(entry: dict, history: Path) -> None:
    history.parent.mkdir(parents=True, exist_ok=True)
    with history.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def apply(pending: Path = PENDING, active_path: Path = ACTIVE, history: Path = HISTORY) -> tuple[bool, str]:
    prop = _read(pending)
    if not prop:
        return False, "ไม่มีข้อเสนอ (รัน `pipeline.py tune propose` ก่อน)"
    if not prop.get("changed"):
        return False, "ข้อเสนอล่าสุดไม่มีอะไรเปลี่ยน"
    cur = _read(active_path) or {"rev": 0, "hook_mix": {}, "slot_best": None}
    if prop["base_rev"] != cur.get("rev", 0):
        return False, "ข้อเสนอเก่าเกินไป (config เปลี่ยนไปแล้ว) รัน `tune propose` ใหม่"
    new = {"rev": cur.get("rev", 0) + 1, "hook_mix": prop["hook_mix"], "slot_best": prop["slot_best"],
           "applied": datetime.now(TZ).isoformat(timespec="seconds"), "proposal_id": prop["id"]}
    _log({"op": "apply", "at": new["applied"], "before": cur, "after": new}, history)
    active_path.parent.mkdir(parents=True, exist_ok=True)
    active_path.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf-8")
    pending.unlink(missing_ok=True)
    return True, f"applied rev {new['rev']}"


def revert(active_path: Path = ACTIVE, history: Path = HISTORY) -> tuple[bool, str]:
    """ย้อนไปค่าก่อน apply ล่าสุด (ซ้ำได้ทีละขั้น); rev ยังเพิ่มเพื่อให้ proposal เก่าใช้ไม่ได้"""
    rows = [json.loads(l) for l in history.read_text(encoding="utf-8").splitlines() if l.strip()] if history.exists() else []
    cur = _read(active_path)
    stack = []  # คำนวณ apply ที่ยังไม่ถูก revert
    for r in rows:
        if r["op"] == "apply":
            stack.append(r)
        elif r["op"] == "revert" and stack:
            stack.pop()
    if not stack or not cur:
        return False, "ไม่มีอะไรให้ย้อน"
    before = stack[-1]["before"]
    restored = {**before, "rev": cur.get("rev", 0) + 1, "reverted": datetime.now(TZ).isoformat(timespec="seconds")}
    _log({"op": "revert", "at": restored["reverted"], "before": cur, "after": restored}, history)
    active_path.write_text(json.dumps(restored, ensure_ascii=False, indent=2), encoding="utf-8")
    return True, f"reverted -> rev {restored['rev']}"


def hook_plan(n: int, day_ordinal: int, active: dict | None = None) -> list[str]:
    """hook type เป้าหมายของ n โพสต์ในวันหนึ่ง (เรียงตาม slot 12:00, 19:30)
    สุ่มแบบถ่วง weight ด้วย seed=วัน (ซ้ำได้) — ทุก arm ที่ weight>0 มีโอกาสออก = exploration; ว่าง = ไม่มี config"""
    active = active if active is not None else current_active()
    mix = active.get("hook_mix") or {}
    if not mix:
        return []
    rng = random.Random(day_ordinal)
    types = sorted(mix)
    picks = rng.choices(types, weights=[mix[t] for t in types], k=n)
    if n == 2 and picks[0] == picks[1] and len(types) > 1:  # วันเดียวกันให้หลากหลาย: อย่างน้อย 1 โพสต์ต่าง type
        picks[1] = rng.choices([t for t in types if t != picks[0]], weights=[mix[t] for t in types if t != picks[0]])[0]
    best = active.get("slot_best")
    if n == 2 and best in SLOTS:
        # type ที่ weight สูงกว่าไปอยู่ slot ที่ดีกว่า
        hi, lo = sorted(picks, key=lambda t: -mix[t])
        picks = [hi, lo] if best == SLOTS[0] else [lo, hi]
    return picks


def render(prop: dict) -> str:
    """ข้อความภาษาไทยสำหรับ report"""
    ev = prop["evidence"]
    L = ["## 6. Auto-tune (ข้อเสนอ — ยังไม่มีผลจนกว่า STP สั่ง apply)", "",
         (f"วิธี: click ต่อ view แบบ beta-binomial; เสนอเมื่อ arm ละ >= {MIN_POSTS} โพสต์/{MIN_VIEWS} views/{MIN_CLICKS} คลิก, "
         f"P(ดีที่สุด) >= {P_WIN:.0%}, lift >= {MIN_LIFT:.0%} และไม่ได้ชนะเพราะโพสต์เดียว; "
         f"ขยับ weight ครั้งละไม่เกิน {MAX_STEP:.0%}, ทุก arm เหลือ >= {EXPLORE_FLOOR:.0%} (exploration)"), ""]
    for title, e in (("hook type", ev["hook"]), ("slot เวลา", ev["slot"])):
        L.append(f"**{title}**: {e['reason']}")
        if e["table"]:
            L += ["", "| arm | โพสต์ | views | คลิก | rate | พอเทียบ | P(ดีสุด) |", "|---|---|---|---|---|---|---|"]
            for k, t in sorted(e["table"].items()):
                L.append(f"| {k} | {t['posts']} | {t['views']:,} | {t['clicks']} | {t['rate']:.2%} | "
                         f"{'ใช่' if t['eligible'] else 'ไม่'} | {t.get('p_best', '-')} |")
        L.append("")
    if prop["changed"]:
        mix = ", ".join(f"{k} {v:.0%}" for k, v in sorted(prop["hook_mix"].items()))
        L += [f"**ข้อเสนอ #{prop['id']}**: hook mix = {mix}; slot ที่ดีกว่า = {prop['slot_best'] or '-'}",
              "", "อนุมัติ: `python3 scripts/pipeline.py tune apply` | ย้อนกลับ: `python3 scripts/pipeline.py tune revert`"]
    else:
        L.append("**ไม่มีข้อเสนอ** — ข้อมูลยังไม่พอ/ยังไม่ชัด คงค่าเดิมไว้ (A/B ยังรันต่อ)")
    return "\n".join(L) + "\n"


def run(action: str = "show") -> int:
    if action == "apply":
        ok, msg = apply()
        print(msg)
        return 0 if ok else 1
    if action == "revert":
        ok, msg = revert()
        print(msg)
        return 0 if ok else 1
    if action == "propose":
        prop = propose(collect())
        save_pending(prop)
        print(render(prop))
        return 0
    print(json.dumps({"active": current_active(), "pending": _read(PENDING) or None}, ensure_ascii=False, indent=2))
    return 0
