"""ดึงรายการโพสต์ของ Page (id, created_time, message) แบบ read-only (GET เท่านั้น) -> output/research/fb_posts_list.json
token ปัจจุบันไม่มี read_insights / pages_read_user_content จึงไม่มี reach, reactions, comments
ห้าม print token. ใช้: python3 scripts/analysis/fb_pull_posts.py"""
import json
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fb_post import GRAPH, load_env, resolve_page_token

env = load_env(); ver = env.get("FB_GRAPH_VERSION", "v27.0"); pid = env["FB_PAGE_ID"]
s = requests.Session(); tok = resolve_page_token(s, env["FB_PAGE_TOKEN"], pid, ver)
url, params, out = f"{GRAPH}/{ver}/{pid}/posts", {"fields": "id,created_time,message,is_published", "limit": 50, "access_token": tok}, []
while url and len(out) < 150:
    r = s.get(url, params=params, timeout=60).json()
    if "error" in r:
        sys.exit(str(r["error"]).replace(tok, "***"))
    out += r["data"]; url = r.get("paging", {}).get("next"); params = None
Path("output/research").mkdir(parents=True, exist_ok=True)
Path("output/research/fb_posts_list.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
print(len(out), "posts saved")
