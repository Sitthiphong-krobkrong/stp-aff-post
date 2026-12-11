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

from scripts.ab_variant import parse_variant  # noqa: E402
from scripts.weekly_report import classify_click, load_clicks  # noqa: E402

TZ = ZoneInfo("Asia/Bangkok")
PKG_DIRS = (("output/ready-to-post", "ready"), ("output/scheduled", "scheduled"), ("output/published", "published"))
_PKG_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})_(\d{2})(\d{2})-")
_URL = re.compile(r"https?://\S+|\b(?:s\.shopee|shope\.ee|fb\.me)\S*", re.I)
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


def collect_posts(root: Path, now: datetime, days: int, insights: dict, clicks: list[dict], self_ranges: list[dict]) -> list[dict]:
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
            cs = [c for c in clicks if item and c["item_id"] == item]
            for c in cs:
                c["kind"] = classify_click(c, when, self_ranges)
            caption = str(post.get("caption") or "")
            hook = next((l.strip() for l in caption.splitlines() if l.strip() and not l.startswith(("พิกัด", "http", "#"))), "")
            posts.append({
                "folder": scrub(pkg.name, 120), "date": when.date().isoformat(), "slot": f"{m.group(2)}:{m.group(3)}",
                "status": "published" if status == "scheduled" and when <= now else status,
                "item_id": scrub(item, 20), "name": scrub(prod.get("name"), 40),
                "variant": parse_variant(sub) or "-", "sub_id": scrub(sub, 60), "hook": scrub(hook, 50),
                "clicks_real": sum(1 for c in cs if c["kind"] == "real"), "clicks_total": len(cs),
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


def build_snapshot(root: Path = ROOT, now: datetime | None = None, days: int = 30) -> dict:
    now = now or datetime.now(TZ)
    clicks = load_clicks(root / "click-reports", now - timedelta(days=days))
    self_ranges = _read(root / "data" / "self_clicks.json").get("ranges", [])
    insights = _read(root / "data" / "fb_insights.json")
    posts = collect_posts(root, now, days, insights, clicks, self_ranges)
    by_sub: dict[str, int] = {}
    for c in clicks:
        by_sub[scrub(c["sub"], 60)] = by_sub.get(scrub(c["sub"], 60), 0) + 1
    return {
        "generated_at": now.isoformat(timespec="seconds"),
        "posts": posts,
        "click_kinds": click_kinds(clicks, posts, self_ranges),
        "sub_clicks": [{"sub_id": k, "clicks": v} for k, v in sorted(by_sub.items(), key=lambda kv: -kv[1])[:30]],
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
