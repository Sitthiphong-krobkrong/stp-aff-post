"""join FB post list + packages + Shopee click report -> output/research/post_join.json (read-only, local)"""
import csv, glob, json, re
from datetime import datetime, timedelta
from pathlib import Path

def norm(s): return re.sub(r"\s+", "", s or "")
fb = json.load(open("output/research/fb_posts_list.json"))
for x in fb:
    x["ict"] = (datetime.strptime(x["created_time"][:19], "%Y-%m-%dT%H:%M:%S") + timedelta(hours=7))
clicks = []
rows = list(csv.reader(open(glob.glob("click-reports/*.csv")[0], encoding="utf-8-sig")))[1:]
for r in rows:
    sid = r[3].strip().rstrip("-")
    clicks.append({"t": datetime.strptime(r[1], "%Y-%m-%d %H:%M:%S"), "sub": sid, "ref": r[4]})
pk = []
for d in sorted(glob.glob("output/published/*/")):
    try:
        p = json.load(open(d + "post.json")); pr = json.load(open(d + "product.json"))
    except Exception: continue
    cap = p.get("caption", "")
    body = [l for l in cap.split("\n") if l.strip() and not l.startswith(("พิกัด", "http", "#"))]
    key = norm(body[0])[:20] if body else ""
    m = next((x for x in fb if key and key in norm(x.get("message", "")) ), None)
    mm = [x for x in fb if key and key in norm(x.get("message", ""))]
    sub = (pr.get("affiliate_sub_id") or p.get("sub_id") or "").rstrip("-")
    link = (p.get("affiliate_link") or "")
    # match fb by link too (older posts)
    if not mm and link:
        mm = [x for x in fb if link.split("/")[-1] in x.get("message", "")]
    pk.append({"folder": d.split("/")[-2], "sub": sub, "name": pr.get("name", "")[:50],
               "category": pr.get("category"), "price": pr.get("offer_price") or pr.get("price_range"),
               "comm_rate": pr.get("commission_rate"), "sales": pr.get("sales_count"),
               "hook": body[0][:60] if body else "", "slot": p.get("target_slot"),
               "fb_times": [x["ict"].strftime("%m-%d %H:%M") for x in mm], "n_images": len(p.get("image_paths", []))})
for k in pk:
    cs = [c for c in clicks if k["sub"] and c["sub"].startswith(k["sub"][:30])]
    k["clicks"] = len(cs); k["fb_ref"] = sum(c["ref"] == "Facebook" for c in cs)
    k["click_hours"] = sorted(c["t"].strftime("%m-%d %H") for c in cs)
json.dump({"packages": pk, "n_clicks": len(clicks), "unmatched": [c["sub"] for c in clicks]}, open("output/research/post_join.json", "w"), ensure_ascii=False, indent=1, default=str)
for k in pk:
    print(f"{k['folder'][:34]:34} c={k['clicks']:2} fb={k['fb_ref']:2} {str(k['price'])[:8]:8} {k['comm_rate']} fbt={k['fb_times']}")
