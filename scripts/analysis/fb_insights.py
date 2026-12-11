"""ดึง post insights (views, reach, clicks, reactions) ของโพสต์ที่เผยแพร่แล้ว → output/research/post_insights.json
ต้องมี read_insights ใน FB_PAGE_TOKEN; metric ชุด v27 (post_impressions* ถูกยกเลิก ใช้ post_media_view แทน)
ห้าม print token. ใช้: .venv/bin/python scripts/analysis/fb_insights.py"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import requests

from scripts.fb_post import load_env, resolve_page_token

METRICS = ["post_media_view", "post_total_media_view_unique", "post_clicks_by_type", "post_reactions_by_type_total"]
OUT = Path("output/research/post_insights.json")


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
        vals = {d["name"]: (d.get("values") or [{}])[0].get("value") for d in r.get("data", [])}
        clicks = vals.get("post_clicks_by_type") or {}
        reacts = vals.get("post_reactions_by_type_total") or {}
        rows.append({
            "id": p["id"], "created_time": p["created_time"],
            "title": (p.get("message") or "").splitlines()[0][:60] if p.get("message") else "",
            "views": vals.get("post_media_view"), "reach": vals.get("post_total_media_view_unique"),
            "link_clicks": clicks.get("link clicks", 0), "other_clicks": clicks.get("other clicks", 0),
            "photo_clicks": clicks.get("photo view", 0), "reactions": sum(reacts.values()) if reacts else 0,
            "error": r.get("error", {}).get("message", "")[:80] if "error" in r else "",
        })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"posts": len(rows), "out": str(OUT)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
