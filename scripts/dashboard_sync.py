"""dashboard_sync — สร้าง snapshot (sanitized) แล้ว POST ไป Cloudflare Worker /api/sync

Safety:
- whitelist field เท่านั้น (ไม่ copy dict ตรง ๆ) -> ไม่มี FB token / affiliate URL / fb post id / path
- ทุก string ผ่าน scrub(): ตัด URL, token-like (EAA..., ยาวติดกัน), path ของเครื่อง
- secret ส่งเฉพาะ header Authorization จาก .env (DASH_SYNC_TOKEN, DASH_URL) ไม่ log ไม่ลง snapshot
- read-only ต่อ data ของ repo: ไม่แก้ไฟล์ใดทั้งสิ้น (ยกเว้น --out เขียน snapshot)
Usage: python3 scripts/dashboard_sync.py [--dry-run] [--out FILE] [--days 30]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.ab_variant import parse_variant
from scripts.auto_tune import (
    MIN_CLICKS,
    MIN_POSTS,
    MIN_VIEWS,
    classify_hook_type,
    p_best,
)
from scripts.weekly_report import (
    classify_click,
    click_coverage,
    is_covered,
    load_clicks,
)

TZ = ZoneInfo("Asia/Bangkok")
PKG_DIRS = (("output/ready-to-post", "ready"), ("output/scheduled", "scheduled"), ("output/published", "published"))
_PKG_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})_(\d{2})(\d{2})-")
_URL = re.compile(r"https?://\S+|\b(?:s\.shopee|shope\.ee|fb\.me)\S*", re.IGNORECASE)
_TOKEN = re.compile(r"\bEAA[A-Za-z0-9]{10,}|\b[A-Za-z0-9_\-]{40,}\b")
_PATH = re.compile(r"(?:/Users|/home)/[^\s]+")
JOBS = ("check-ready", "mark-published", "daily-report", "daily-shortlist", "auto-prepare", "import-reports", "weekly-report")
JOB_MAX_HOURS = 26


def scrub(v, limit: int = 80) -> str:
    s = _PATH.sub("", _TOKEN.sub("", _URL.sub("", str(v or ""))))
    return " ".join(s.split())[:limit]


def _read(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def collect_posts(root: Path, now: datetime, days: int, insights: dict, clicks: list[dict], self_ranges: list[dict],
                  coverage: list | None = None) -> list[dict]:
    since = now - timedelta(days=days)
    posts = []
    for d, status in PKG_DIRS:
        base = root / d
        for pkg in sorted(p for p in base.glob("*") if p.is_dir()) if base.exists() else []:
            m = _PKG_RE.match(pkg.name)
            if not m:
                continue
            when = datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}:{m.group(3)}").replace(tzinfo=TZ)
            if when < since:
                continue
            post, prod = _read(pkg / "post.json"), _read(pkg / "product.json")
            sub = str(prod.get("affiliate_sub_id") or post.get("sub_id") or "")
            item = str(prod.get("item_id") or "")
            fb_id = (post.get("fb_scheduled") or {}).get("photos") if isinstance(post.get("fb_scheduled"), dict) else None
            ins = insights.get(fb_id or "", {}) if fb_id else {}
            cs = [c for c in clicks if item and c["item_id"] == item and c.get("variant") != "V"]  # -V = Reels ไม่ปนโพสต์รูป
            for c in cs:
                c["kind"] = classify_click(c, when, self_ranges)
            # ไม่มี click report ครอบคลุมเวลาโพสต์ -> ไม่รู้ (None) ไม่ใช่ 0 (กฎเดียวกับ weekly_report)
            known = bool(cs) or is_covered(when, coverage)
            caption = str(post.get("caption") or "")
            hook = next((l.strip() for l in caption.splitlines() if l.strip() and not l.startswith(("พิกัด", "http", "#"))), "")
            posts.append({
                "folder": scrub(pkg.name, 120), "date": when.date().isoformat(), "slot": f"{m.group(2)}:{m.group(3)}",
                "status": "published" if status == "scheduled" and when <= now else status,
                "item_id": scrub(item, 20), "name": scrub(prod.get("name"), 40),
                "variant": parse_variant(sub) or "-", "sub_id": scrub(sub, 60), "hook": scrub(hook, 50),
                "hook_type": scrub(classify_hook_type(hook), 20),
                "clicks_real": sum(1 for c in cs if c["kind"] == "real") if known else None,
                "clicks_total": len(cs) if known else None,
                "views": _num(ins.get("views")), "reactions": _num(ins.get("reactions")), "comments": _num(ins.get("comments")),
            })
    return sorted(posts, key=lambda p: (p["date"], p["slot"]))


def click_kinds(clicks: list[dict], posts: list[dict], self_ranges: list[dict]) -> dict:
    when = {p["item_id"]: datetime.fromisoformat(f"{p['date']}T{p['slot']}").replace(tzinfo=TZ) for p in posts if p["item_id"]}
    k = {"real": 0, "pre": 0, "other": 0, "self": 0}
    for c in clicks:
        k[classify_click(c, when.get(c["item_id"]), self_ranges)] += 1
    return k


def collect_jobs(root: Path, now: datetime) -> list[dict]:
    hb = _read(root / "output" / "logs" / "last_run.json") or {}
    out = []
    for job in JOBS:
        ts = hb.get(job)
        age = None
        try:
            age = round((now - datetime.fromisoformat(ts)).total_seconds() / 3600, 1) if ts else None
        except ValueError:
            ts = None
        out.append({"job": job, "last_run": scrub(ts, 30) if ts else None, "age_h": age,
                    "ok": age is not None and age <= JOB_MAX_HOURS})
    return out


def collect_usage(root: Path, days: int) -> list[dict]:
    from scripts.usage_stats import load_log, summarize
    try:
        rows = summarize(load_log(root / "data" / "usage_log.jsonl"), by="day", days=days)
    except Exception:  # noqa: BLE001 — usage ไม่พร้อม = ส่งว่าง ไม่ให้ sync ตาย
        return []
    return [{"day": r["period"], "claude_tokens": int(r["claude_tokens"]), "claude_active_min": round(r["claude_active_s_est"] / 60),
             "script_min": round(r["script_wall_s"] / 60, 1), "script_runs": r["script_runs"], "codex_tokens": int(r["codex_tokens"])}
            for r in rows]


def _arms(posts: list[dict], key: str) -> dict[str, dict]:
    """รวมต่อ arm จากโพสต์ที่ publish แล้ว; views/rate นับเฉพาะโพสต์ที่รู้ views (ไม่เดา denominator)"""
    arms: dict[str, dict] = {}
    for p in posts:
        a = arms.setdefault(p[key], {"posts": 0, "posts_with_clicks": 0, "posts_with_views": 0, "views": 0, "clicks": 0, "clicks_all": 0})
        a["posts"] += 1
        if p["clicks_real"] is None:
            continue  # ไม่รู้ยอดคลิก ห้ามเอา views ไปเป็นตัวหาร
        a["posts_with_clicks"] += 1
        a["clicks_all"] += p["clicks_real"]
        if p["views"] is not None:
            a["posts_with_views"] += 1
            a["views"] += int(p["views"])
            a["clicks"] += p["clicks_real"]
    return arms


def _arm_rows(arms: dict[str, dict]) -> list[dict]:
    comparable = {k: a for k, a in arms.items() if a["views"] > 0}
    pb = p_best(comparable) if len(comparable) >= 2 else {}
    rows = []
    for k, a in arms.items():
        known = a["posts_with_clicks"] > 0
        rows.append({"arm": scrub(k, 20), "posts": a["posts"], "posts_with_views": a["posts_with_views"], "views": a["views"],
                     "clicks": a["clicks"] if known else None, "clicks_all": a["clicks_all"] if known else None,
                     "per_1k": round(a["clicks"] / a["views"] * 1000, 2) if a["views"] else None,
                     "p_best": round(pb[k], 3) if k in pb else None,
                     "enough": a["posts_with_views"] >= MIN_POSTS and a["views"] >= MIN_VIEWS and a["clicks"] >= MIN_CLICKS})
    return sorted(rows, key=lambda r: -(r["per_1k"] or 0))


def _mix(d) -> dict:
    return {scrub(k, 20): round(float(v), 3) for k, v in (d or {}).items() if isinstance(v, (int, float))}


def collect_tune(root: Path) -> dict:
    """active + pending จาก auto_tune (read-only, whitelist; reason เป็นข้อความ scrub แล้ว)"""
    act, pen = _read(root / "config" / "tune_active.json"), _read(root / "data" / "tune_pending.json")
    ev = pen.get("evidence") or {}
    return {
        "active": {"rev": int(act.get("rev") or 0), "hook_mix": _mix(act.get("hook_mix")), "slot_best": scrub(act.get("slot_best"), 5) or None},
        "pending": ({"id": scrub(pen.get("id"), 12), "changed": bool(pen.get("changed")), "hook_mix": _mix(pen.get("hook_mix")),
                     "slot_best": scrub(pen.get("slot_best"), 5) or None, "created": scrub(pen.get("created"), 30),
                     "reason_hook": scrub((ev.get("hook") or {}).get("reason"), 120),
                     "reason_slot": scrub((ev.get("slot") or {}).get("reason"), 120)} if pen else None),
    }


def build_insights(root: Path, posts: list[dict]) -> dict:
    pub = [p for p in posts if p["status"] == "published"]
    return {
        "hooks": _arm_rows(_arms(pub, "hook_type")),
        "ab": _arm_rows(_arms([p for p in pub if p["variant"] in ("A", "B")], "variant")),
        "recent": [{"date": p["date"], "slot": p["slot"], "name": p["name"], "variant": p["variant"], "hook_type": p["hook_type"],
                    "hook": p["hook"], "views": p["views"], "clicks": p["clicks_real"]} for p in pub[-15:][::-1]],
        "tune": collect_tune(root),
        "thresholds": {"min_posts": MIN_POSTS, "min_views": MIN_VIEWS, "min_clicks": MIN_CLICKS},
    }


def build_snapshot(root: Path = ROOT, now: datetime | None = None, days: int = 30) -> dict:
    now = now or datetime.now(TZ)
    clicks = load_clicks(root / "click-reports", now - timedelta(days=days))
    self_ranges = _read(root / "data" / "self_clicks.json").get("ranges", [])
    insights = _read(root / "data" / "fb_insights.json")
    coverage = click_coverage(root / "click-reports")
    posts = collect_posts(root, now, days, insights, clicks, self_ranges, coverage)
    # ทุกโพสต์ที่ถึงเวลาแล้วไม่มีข้อมูล และไม่มีคลิกเลย -> ยอดสรุปเป็น "ไม่มีข้อมูล"
    due = [p for p in posts if datetime.fromisoformat(f"{p['date']}T{p['slot']}").replace(tzinfo=TZ) <= now]
    no_data = not clicks and bool(due) and all(p["clicks_real"] is None for p in due)
    by_sub: dict[str, int] = {}
    for c in clicks:
        by_sub[scrub(c["sub"], 60)] = by_sub.get(scrub(c["sub"], 60), 0) + 1
    return {
        "generated_at": now.isoformat(timespec="seconds"),
        "posts": posts,
        "click_kinds": None if no_data else click_kinds(clicks, posts, self_ranges),
        "sub_clicks": [{"sub_id": k, "clicks": v} for k, v in sorted(by_sub.items(), key=lambda kv: -kv[1])[:30]],
        "insights": build_insights(root, posts),
        "usage": collect_usage(root, days),
        "jobs": collect_jobs(root, now),
    }


def post_snapshot(url: str, token: str, snap: dict, opener=urllib.request.urlopen) -> int:
    req = urllib.request.Request(url.rstrip("/") + "/api/sync", data=json.dumps(snap).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with opener(req, timeout=30) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="สร้าง snapshot แต่ไม่ส่ง")
    ap.add_argument("--out", help="เขียน snapshot เป็นไฟล์ (ใช้กับ wrangler dev)")
    ap.add_argument("--days", type=int, default=30)
    a = ap.parse_args()
    snap = build_snapshot(days=a.days)
    if a.out:
        Path(a.out).write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"snapshot: {len(snap['posts'])} posts, {len(snap['usage'])} usage days")
    if a.dry_run:
        return 0
    url, token = os.environ.get("DASH_URL") or _env_file("DASH_URL"), os.environ.get("DASH_SYNC_TOKEN") or _env_file("DASH_SYNC_TOKEN")
    if not url or not token:
        print("ไม่มี DASH_URL / DASH_SYNC_TOKEN ใน .env — ข้ามการส่ง (ใช้ --dry-run/--out ได้)")
        return 0
    code = post_snapshot(url, token, snap)
    print(f"sync -> HTTP {code}")
    return 0 if code == 200 else 1


def _env_file(key: str) -> str:
    p = ROOT / ".env"
    if not p.exists():
        return ""
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


if __name__ == "__main__":
    sys.exit(main())
