"""ดึง post insights (views, reach, clicks, reactions) ของโพสต์ที่เผยแพร่แล้ว → output/research/post_insights.json
ต้องมี read_insights ใน FB_PAGE_TOKEN; metric ชุด v27 (post_impressions* ถูกยกเลิก ใช้ post_media_view แทน)
ห้าม print token. ใช้: .venv/bin/python scripts/analysis/fb_insights.py"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import requests

from scripts.fb_post import load_env, resolve_page_token
from scripts.weekly_report import lifetime_value

METRICS = ["post_media_view", "post_total_media_view_unique", "post_clicks_by_type", "post_reactions_by_type_total"]
OUT = Path("output/research/post_insights.json")


def build_row(p: dict, vals: dict, resp: dict) -> dict:
    """metric ที่ FB ไม่คืน = None (ไม่มีข้อมูล) ไม่ใช่ 0"""
    clicks, reacts = vals.get("post_clicks_by_type"), vals.get("post_reactions_by_type_total")
    by_type = (lambda k: clicks.get(k, 0)) if isinstance(clicks, dict) else (lambda k: None)
    return {
        "id": p["id"], "created_time": p["created_time"],
        "title": (p.get("message") or "").splitlines()[0][:60] if p.get("message") else "",
        "views": vals.get("post_media_view"), "reach": vals.get("post_total_media_view_unique"),
        "link_clicks": by_type("link clicks"), "other_clicks": by_type("other clicks"),
        "photo_clicks": by_type("photo view"),
        "reactions": sum(reacts.values()) if isinstance(reacts, dict) else None,
        "error": resp.get("error", {}).get("message", "")[:80] if "error" in resp else "",
    }


def main() -> int:
    env = load_env()
    ver, pid = env.get("FB_GRAPH_VERSION", "v27.0"), env["FB_PAGE_ID"]
    s = requests.Session()
    pt = resolve_page_token(s, env["FB_PAGE_TOKEN"], pid, ver)
    base = f"https://graph.facebook.com/{ver}"
    posts = s.get(f"{base}/{pid}/posts", params={"fields": "id,created_time,message", "limit": 50,
                                                  "access_token": pt}, timeout=30).json().get("data", [])
    rows = []
    for p in posts:
        r = s.get(f"{base}/{p['id']}/insights", params={"metric": ",".join(METRICS), "access_token": pt},
                  timeout=30).json()
        vals = {m: lifetime_value(r, m) for m in METRICS}
        rows.append(build_row(p, vals, r))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"posts": len(rows), "out": str(OUT)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
