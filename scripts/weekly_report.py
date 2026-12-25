"""weekly_report — รายงานรายสัปดาห์ภาษาไทย -> output/reports/weekly-<date>.md

รวม: FB insights (views/reactions/comments ต่อโพสต์) + Shopee clicks ตาม Sub ID (click-reports/*.csv)
     + A/B (Sub ID suffix -A/-B, slot 12:00 vs 19:30; โพสต์เก่าเป็น 21:00) + orders (หัก non-organic ตาม data/report_exclusions.json)
- sample เล็ก: รายงานแสดงจำนวนโพสต์/คลิกเสมอ และไม่สรุป significance
- FB fetch เป็น GET เท่านั้น, fail-soft ต่อโพสต์; token อ่านจาก .env ไม่เขียนลง cache/report
- คลิก: Shopee นับได้เฉพาะช่วงที่ export มา (นอกช่วง = "ไม่มีข้อมูล" ไม่ใช่ 0); FB ใช้ post_clicks_by_type
- views metric ชื่อเปลี่ยนบ่อยตาม Graph version -> ลองตามลำดับ VIEW_METRICS; ไม่ได้ = แสดง "-" ไม่เดา
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.ab_variant import parse_variant

TZ = ZoneInfo("Asia/Bangkok")
ROOT = Path(__file__).resolve().parent.parent
PKG_DIRS = ("output/scheduled", "output/published")
INSIGHTS_CACHE = ROOT / "data" / "fb_insights.json"
EXCLUSIONS = ROOT / "data" / "report_exclusions.json"
PERF = ROOT / "data" / "performance.json"
SELF_CLICKS = ROOT / "data" / "self_clicks.json"
REPORT_DIR = ROOT / "output" / "reports"
VIEW_METRICS = ("post_media_view", "post_impressions_unique")
CLICK_METRIC = "post_clicks_by_type"
_PKG_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})_(\d{2})(\d{2})-")
_SUB_COL = ("sub_id", "sub id", "subid")
VIDEO_CREDITS = 50  # Google Flow credit ต่อคลิป (STP 11 ธ.ค.) — override ได้ด้วย product.json "video_credits"
VIDEO_SLOT = (20, 30)  # Reel 20:30 วันเดียวกับ pack (ตั้งแต่ 22 ธ.ค. 2026)
VIDEO_SLOT_OLD = (22, 0)  # pack ก่อน 22 ธ.ค. 2026 โพสต์ Reel 22:00 — report ย้อนหลังต้องเทียบเวลาเดิม
VIDEO_SLOT_CHANGE = date(2026, 12, 22)
NA = "ไม่มีข้อมูล (not available)"
_MIN_PER_ARM = 30  # click ต่อ variant ที่ถือว่าเริ่มพอดูทิศทาง (ไม่ใช่ significance)


def _read(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def load_posts(root: Path = ROOT, now: datetime | None = None, days: int = 7) -> list[dict]:
    """pack ที่โพสต์แล้วและอยู่ในช่วง days วันล่าสุด (เวลาจากชื่อโฟลเดอร์ ICT)"""
    now = now or datetime.now(TZ)
    since = now - timedelta(days=days)
    out = []
    for d in PKG_DIRS:
        base = root / d
        for pkg in sorted(base.glob("*/")) if base.exists() else []:
            m = _PKG_RE.match(pkg.name)
            if not m:
                continue
            when = datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}:{m.group(3)}").replace(tzinfo=TZ)
            if not (since <= when <= now):
                continue
            post, prod = _read(pkg / "post.json"), _read(pkg / "product.json")
            sub = str(prod.get("affiliate_sub_id") or post.get("sub_id") or "")
            caption = str(post.get("caption") or "")
            hook = next((l.strip() for l in caption.splitlines() if l.strip() and not l.startswith(("พิกัด", "http", "#"))), "")
            out.append({
                "folder": pkg.name, "when": when, "slot": f"{m.group(2)}:{m.group(3)}",
                "item_id": str(prod.get("item_id") or ""), "name": str(prod.get("name") or "")[:40],
                "sub_id": sub, "variant": parse_variant(sub) or "-", "hook": hook[:50], "hook_full": hook,
                "fb_id": (post.get("fb_scheduled") or {}).get("photos"),
                # Reels ของ pack นี้ (ตั้งเวลาแล้ว + มีลิงก์ -V) — นับ credit และเวลาโพสต์วิดีโอ
                "reel": bool((post.get("fb_scheduled") or {}).get("reel")) and parse_variant(str(prod.get("video_sub_id") or "")) == "V",
                "video_credits": float(prod.get("video_credits") or VIDEO_CREDITS),
                "video_when": when.replace(**dict(zip(("hour", "minute"), VIDEO_SLOT if when.date() >= VIDEO_SLOT_CHANGE else VIDEO_SLOT_OLD))),
            })
    return sorted(out, key=lambda p: p["when"])


def click_coverage(csv_dir: Path) -> list[tuple[datetime, datetime]]:
    """ช่วงวันที่ที่ click report แต่ละไฟล์มีข้อมูลจริง (วันแรก-วันสุดท้ายที่มีคลิก) — นอกช่วงนี้ = ไม่รู้ ไม่ใช่ 0"""
    out = []
    for p in sorted(csv_dir.glob("*.csv")) if csv_dir.exists() else []:
        ts = []
        with p.open(encoding="utf-8-sig", newline="") as f:
            rd = csv.DictReader(f)
            hdr = rd.fieldnames or []
            if not any(h.strip().lower() in _SUB_COL for h in hdr) or len(hdr) < 2:
                continue
            for row in rd:
                try:
                    ts.append(datetime.strptime((row.get(hdr[1]) or "").strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=TZ))
                except ValueError:
                    continue
        if ts:
            out.append((min(ts).replace(hour=0, minute=0, second=0), max(ts).replace(hour=23, minute=59, second=59)))
    return out


def is_covered(when: datetime, coverage: list | None) -> bool:
    """coverage=None = ผู้เรียกไม่ได้ส่งช่วงมา (ถือว่าครบ)"""
    return coverage is None or any(a <= when <= b for a, b in coverage)


def load_clicks(csv_dir: Path, since: datetime) -> list[dict]:
    seen: set[str] = set()
    out = []
    for p in sorted(csv_dir.glob("*.csv")) if csv_dir.exists() else []:
        with p.open(encoding="utf-8-sig", newline="") as f:
            rd = csv.DictReader(f)
            hdr = rd.fieldnames or []
            col = next((h for h in hdr if h.strip().lower() in _SUB_COL), None)
            if not col or len(hdr) < 2:
                continue
            for row in rd:
                cid = (row.get(hdr[0]) or "").strip()
                if cid in seen:
                    continue
                seen.add(cid)
                try:
                    t = datetime.strptime((row.get(hdr[1]) or "").strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=TZ)
                except ValueError:
                    continue
                if t < since:
                    continue
                sub = row.get(col, "")
                m = re.search(r"\d{8,}", sub)
                out.append({"t": t, "sub": sub.strip().rstrip("-"), "item_id": m.group(0) if m else "",
                            "variant": parse_variant(sub) or "-", "ref": (row.get(hdr[-1]) or "").strip()})
    return out


def lifetime_value(resp: dict, metric: str):
    """ค่า lifetime ของ metric; บาง metric คืน period=day มาด้วยชื่อเดียวกัน ห้ามใช้ทับ"""
    for d in resp.get("data") or []:
        if d.get("name", metric) == metric and d.get("period", "lifetime") == "lifetime":
            return (d.get("values") or [{}])[0].get("value")
    return None


def _session():
    """GET ที่ retry เมื่อเน็ตยังไม่พร้อม (launchd รันตอน Mac เพิ่งตื่น) หรือ FB ตอบ 429/5xx"""
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    retry = Retry(total=5, backoff_factor=5, status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=("GET",), raise_on_status=False)
    s = requests.Session()
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s


def fetch_reels(since: datetime, cache: Path = INSIGHTS_CACHE, session=None, env: dict | None = None) -> list[str]:
    """เก็บตัวเลข Reels ที่เผยแพร่แล้วบน Page ลง cache (รวมตัวที่ STP ตั้งเวลาเองในแอป ไม่มี record ใน output/)
    คืน video id ที่เผยแพร่ตั้งแต่ since ; GET เท่านั้น ; ตัวไหนอ่านเลขไม่ได้ = ไม่ใส่ key"""
    from scripts.fb_post import GRAPH, load_env, resolve_page_token
    env = env or load_env()
    ver, pid = env.get("FB_GRAPH_VERSION", "v27.0"), env["FB_PAGE_ID"]
    s = session or _session()
    tok = resolve_page_token(s, env["FB_PAGE_TOKEN"], pid, ver)

    def get(path: str, **params) -> dict:
        return s.get(f"{GRAPH}/{ver}/{path}", timeout=30, params={**params, "access_token": tok}).json()

    listing = get(f"{pid}/video_reels", fields="id,post_id,created_time,description", limit=25)
    if "error" in listing or "data" not in listing:
        raise RuntimeError("อ่าน video_reels ไม่ได้")
    data, found = _read(cache), []
    for reel in listing["data"]:
        # เวลาเผยแพร่จริงอยู่ที่ post; created_time ของวิดีโออาจเป็นเวลาอัปโหลด
        post = get(f"{pid}_{reel['post_id']}", fields="created_time,shares") if reel.get("post_id") else {}
        stamp = post.get("created_time") or reel.get("created_time")
        if not stamp:
            continue
        published = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%S%z").astimezone(TZ)
        if published < since:
            continue
        rec = {"kind": "reel", "fetched": datetime.now(TZ).isoformat(timespec="seconds"),
               "published": published.isoformat(timespec="seconds"),
               "hook": next((ln.strip() for ln in (reel.get("description") or "").splitlines() if ln.strip()), "")[:50]}
        if "error" not in post and post:
            rec["shares"] = (post.get("shares") or {}).get("count", 0)
        node = get(reel["id"], fields="likes.summary(total_count).limit(0),comments.summary(total_count).limit(0)")
        if "error" not in node:
            rec["reactions"] = (node.get("likes") or {}).get("summary", {}).get("total_count")
            rec["comments"] = (node.get("comments") or {}).get("summary", {}).get("total_count")
        ins = get(f"{reel['id']}/video_insights")
        if "error" not in ins:
            vals = {d.get("name"): (d.get("values") or [{}])[0].get("value") for d in ins.get("data") or []}
            if vals.get("blue_reels_play_count") is not None:
                rec["views"], rec["views_metric"] = vals["blue_reels_play_count"], "blue_reels_play_count"
            if vals.get("post_video_avg_time_watched") is not None:
                rec["avg_watch_ms"] = vals["post_video_avg_time_watched"]
        data[reel["id"]] = rec
        found.append(reel["id"])
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return found


def manual_reel_times(mapping: dict, insights: dict) -> dict[str, datetime]:
    """{item_id: เวลาเผยแพร่} จาก data/reels.json ; ใช้เวลาจริงจาก cache ของวันนั้นถ้ามี ไม่มี = 12:00"""
    by_day = {r["published"][:10]: datetime.fromisoformat(r["published"])
              for r in insights.values() if r.get("kind") == "reel"}
    out = {}
    for item_id, day in (mapping.get("published") or {}).items():
        out[item_id] = by_day.get(day) or datetime.fromisoformat(f"{day}T12:00").replace(tzinfo=TZ)
    return out


def reel_section(insights: dict, since: datetime, now: datetime) -> list[str]:
    """ตาราง Reels บน Page จาก cache (ตัวเลข ณ เวลาที่ดึงล่าสุด)"""
    rows = sorted((datetime.fromisoformat(r["published"]), r) for r in insights.values()
                  if r.get("kind") == "reel" and since <= datetime.fromisoformat(r["published"]) <= now)
    if not rows:
        return []
    L = ["", "## 1b. Reels บน Page", "",
         "| วัน/เวลา | views | reactions | comments | shares | ดูเฉลี่ย (วิ) | hook |", "|---|---|---|---|---|---|---|"]
    for when, r in rows:
        avg = r.get("avg_watch_ms")
        L.append(f"| {when:%d/%m %H:%M} | {_n(r.get('views'))} | {_n(r.get('reactions'))} | {_n(r.get('comments'))} | "
                 f"{_n(r.get('shares'))} | {'-' if avg is None else f'{avg / 1000:.1f}'} | {r.get('hook', '')} |")
    return L


def fetch_insights(posts: list[dict], cache: Path = INSIGHTS_CACHE, session=None, env: dict | None = None) -> dict:
    """GET insights ต่อโพสต์ -> cache; โพสต์ที่ fail ข้าม (ไม่เดา). คืน cache ทั้งก้อน"""
    from scripts.fb_post import GRAPH, load_env, resolve_page_token
    env = env or load_env()
    ver, pid = env.get("FB_GRAPH_VERSION", "v27.0"), env["FB_PAGE_ID"]
    s = session or _session()
    tok = resolve_page_token(s, env["FB_PAGE_TOKEN"], pid, ver)
    data = _read(cache)
    for p in posts:
        if not p["fb_id"]:
            continue
        rec: dict = {"fetched": datetime.now(TZ).isoformat(timespec="seconds")}
        # Graph API ต้องใช้ {page_id}_{post_id}; id เปล่าได้ error #12
        gid = p["fb_id"] if "_" in p["fb_id"] else f"{pid}_{p['fb_id']}"
        r = s.get(f"{GRAPH}/{ver}/{gid}", timeout=30, params={
            "fields": "reactions.summary(total_count).limit(0),comments.summary(total_count).limit(0),shares",
            "access_token": tok}).json()
        if "error" not in r:
            rec["reactions"] = (r.get("reactions") or {}).get("summary", {}).get("total_count")
            rec["comments"] = (r.get("comments") or {}).get("summary", {}).get("total_count")
            rec["shares"] = (r.get("shares") or {}).get("count", 0)
        # คลิกลิงก์ฝั่ง FB (ต้องมี read_insights); ไม่ได้ = ไม่ใส่ key ไม่เดาเป็น 0
        cr = s.get(f"{GRAPH}/{ver}/{gid}/insights", timeout=30,
                   params={"metric": CLICK_METRIC, "access_token": tok}).json()
        cvals = lifetime_value(cr, CLICK_METRIC) if "error" not in cr else None
        if isinstance(cvals, dict):
            rec["fb_link_clicks"] = cvals.get("link clicks", 0)
        for metric in VIEW_METRICS:
            ir = s.get(f"{GRAPH}/{ver}/{gid}/insights", timeout=30,
                       params={"metric": metric, "access_token": tok}).json()
            vals = (ir.get("data") or [{}])[0].get("values") if "error" not in ir else None
            if vals:
                rec["views"], rec["views_metric"] = vals[0].get("value"), metric
                break
        data[p["fb_id"]] = rec
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data


def orders_organic(perf: dict, exclusions: dict, item_ids: set[str]) -> tuple[int, int]:
    """(organic, excluded) รวมเฉพาะ item ที่โพสต์ในช่วง; exclusions = [{item_id, orders, note}]"""
    total = sum(int((perf.get(i) or {}).get("orders") or 0) for i in item_ids)
    excl = sum(int(e.get("orders") or 0) for e in exclusions.get("orders", []) if str(e.get("item_id")) in item_ids)
    excl = min(excl, total)
    return total - excl, excl


def classify_click(c: dict, when: datetime | None, self_ranges: list[dict]) -> str:
    """self = อยู่ในช่วงที่ STP ระบุเอง | pre = ก่อนเวลาโพสต์ | other = referrer ไม่ใช่ Facebook / ไม่มี pack | real = FB หลังโพสต์
    (heuristic: report ไม่มี IP/device จึงแยกคนจริงเด็ดขาดไม่ได้ — real = น่าจะเป็นคนอื่นมากที่สุด)"""
    for r in self_ranges:
        try:
            a = datetime.strptime(r["start"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
            b = datetime.strptime(r["end"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
        except (KeyError, ValueError):
            continue
        if a <= c["t"] <= b:
            return "self"
    if when is None:
        return "other"
    if c["t"] < when:
        return "pre"
    return "real" if c["ref"].lower() == "facebook" else "other"


def _video_section(posts: list[dict], clicks: list[dict], orders: dict | None, now: datetime, days: int,
                   published_reels: int = 0) -> list[str]:
    """ช่องทาง: รูป A / รูป B / FB Reels (-V) แยกกัน + credit ต่อคลิก/ต่อ order
    Shopee Video (ติดสินค้าในแอป) ไม่มี Sub ID — ดูยอดใน Shopee เอง ไม่อยู่ในตารางนี้"""
    reels = [p for p in posts if p.get("reel")]
    vclicks = sum(1 for c in clicks if c.get("variant") == "V" and c["kind"] == "real")
    vall = sum(1 for c in clicks if c.get("variant") == "V")
    ord_by = {"A": 0, "B": 0, "V": 0}
    if orders:
        since = now - timedelta(days=days)
        from scripts.order_attribution import summarize
        win = {k: o for k, o in orders.items() if not o.get("order_time") or datetime.fromisoformat(o["order_time"]) >= since}
        for v, e in summarize(win)["by_variant"].items():
            if v in ord_by:
                ord_by[v] = e["orders"]
    L = ["", "## 2b. ช่องทาง: รูป A / รูป B / FB Reels (-V)", "",
         "| ช่องทาง | โพสต์ | คลิก คนอื่น | order |", "|---|---|---|---|"]
    for v in ("A", "B"):
        g = [p for p in posts if p["variant"] == v]
        k = [p["clicks"] for p in g if p["clicks"] is not None]
        L.append(f"| รูป {v} | {len(g)} | {sum(k) if k or not g else '-'} | {ord_by[v]} |")
    vunknown = bool(reels) and not vall and all(p.get("video_clicks") is None for p in reels)
    L.append(f"| FB Reels (-V) | {max(len(reels), published_reels)} | {'-' if vunknown else f'{vclicks} (ทั้งหมด {vall})'} | {ord_by['V']} |")
    credits = sum(p["video_credits"] for p in reels)
    if reels:
        per_click = f"{credits / vclicks:,.0f}" if vclicks else "-"
        per_order = f"{credits / ord_by['V']:,.0f}" if ord_by["V"] else "-"
        L += ["", (f"ต้นทุนวิดีโอ: {len(reels)} คลิป x ~{credits / len(reels):.0f} = **{credits:,.0f} Flow credits** | "
              f"credits ต่อคลิก {per_click} | credits ต่อ order {per_order}"),
              "(sample เล็ก อ่านเป็นทิศทาง; คลิกต่อคลิปวิดีโอเทียบกับรูปได้หยาบๆ เพราะ reach คนละแบบ)"]
    else:
        L += ["", "(ยังไม่มี Reels ที่ตั้งเวลาด้วยลิงก์ -V ในช่วงนี้)"]
    L.append("- Shopee Video: ติดสินค้าในแอป Shopee ยอดนับในระบบ Shopee เอง (ไม่มี Sub ID) — ดูใน Shopee Affiliate > รายงาน ไม่รวมในตารางนี้")
    return L


def _n(v) -> str:
    return "-" if v is None else f"{v:,}"


def build(posts: list[dict], clicks: list[dict], insights: dict, perf: dict, exclusions: dict,
          days: int, now: datetime, title: str = "รายงานรายสัปดาห์", self_ranges: list[dict] | None = None,
          orders: dict | None = None, coverage: list | None = None,
          reel_times: dict[str, datetime] | None = None) -> str:
    when_by_item = {p["item_id"]: p["when"] for p in posts if p["item_id"]}
    video_when = {**(reel_times or {}),
                  **{p["item_id"]: p["video_when"] for p in posts if p["item_id"] and p.get("reel")}}
    for c in clicks:
        if c.get("variant") == "V":  # ช่อง Reels: เทียบเวลากับ 22:00 ของวิดีโอ ไม่ใช่เวลาโพสต์รูป
            c["kind"] = classify_click(c, video_when.get(c["item_id"]), self_ranges or [])
        else:
            c["kind"] = classify_click(c, when_by_item.get(c["item_id"]), self_ranges or [])
    kinds = {k: sum(1 for c in clicks if c["kind"] == k) for k in ("real", "pre", "other", "self")}
    by_item = defaultdict(list)
    for c in clicks:
        by_item[c["item_id"]].append(c)
    for p in posts:
        cs = [c for c in by_item.get(p["item_id"], []) if c.get("variant") != "V"] if p["item_id"] else []  # -V ไม่ปนโพสต์รูป
        p["clicks"] = sum(1 for c in cs if c["kind"] == "real")  # นับเฉพาะคลิกที่น่าจะเป็นคนอื่น
        p["video_clicks"] = sum(1 for c in by_item.get(p["item_id"], []) if c.get("variant") == "V" and c["kind"] == "real") if (p["item_id"] and p.get("reel")) else 0
        p["clicks_fb"] = len(cs)  # ทั้งหมดรวมทุกประเภท (แสดงในวงเล็บ)
        # ไม่มี click report ครอบคลุมเวลาโพสต์ -> ไม่รู้ (None) ไม่ใช่ 0
        if not cs and not is_covered(p["when"], coverage):
            p["clicks"] = p["clicks_fb"] = None
        if p.get("reel") and not p["video_clicks"] and not is_covered(p["video_when"], coverage):
            p["video_clicks"] = None
        ins = insights.get(p["fb_id"] or "", {})
        p["views"], p["reactions"], p["comments"] = ins.get("views"), ins.get("reactions"), ins.get("comments")
        p["fb_link_clicks"] = ins.get("fb_link_clicks")
    missing = sum(1 for p in posts if p["clicks"] is None)
    total = NA if posts and missing == len(posts) and not clicks else f"**{len(clicks)} คลิก**"
    start = (now - timedelta(days=days)).strftime("%d %b")
    L = [f"# STP Picks — {title} ({start} - {now.strftime('%d %b %Y')})", "",
         f"> sample: **{len(posts)} โพสต์**, {total} — เล็กมาก อ่านเป็นทิศทาง ไม่ใช่ข้อสรุป (ไม่ได้ทดสอบ significance)",
         (f"> คลิกแยกประเภท: คนอื่น(FB หลังโพสต์) **{kinds['real']}** | ก่อนโพสต์ {kinds['pre']} | referrer อื่น/ไม่มี pack {kinds['other']} | ช่วงที่ STP ระบุเอง {kinds['self']}"
         " — ตารางด้านล่างนับเฉพาะ \"คนอื่น\"; ไม่มี IP/device จึงเป็น heuristic ไม่ใช่ข้อเท็จจริง"), ""]
    if total == NA:
        del L[-2]  # ไม่มีข้อมูลเลย ไม่แสดงตารางสรุปประเภทที่เป็น 0
    if missing:
        until = f"ข้อมูลล่าสุดถึง {max(b for _, b in coverage):%d/%m/%Y}" if coverage else "ไม่มีไฟล์ใน click-reports/"
        L.insert(-1, f"> **คลิก Shopee {NA} สำหรับ {missing}/{len(posts)} โพสต์** ({until}) — export Click report ใหม่จาก Shopee Affiliate "
                     "มาไว้ใน `click-reports/`; ช่อง `-` = ไม่รู้ ไม่ใช่ 0 และยอดรวมด้านล่างนับเฉพาะโพสต์ที่มีข้อมูล")
    L += ["## 1. ต่อโพสต์", "", "| วัน/เวลา | v | สินค้า | views | reactions | คลิกลิงก์ (FB) | คลิก Shopee คนอื่น (ทั้งหมด) | hook |", "|---|---|---|---|---|---|---|---|"]
    for p in posts:
        L.append(f"| {p['when']:%d/%m} {p['slot']} | {p['variant']} | {p['name']} | {_n(p['views'])} | {_n(p['reactions'])} | {_n(p['fb_link_clicks'])} | "
                 f"{'-' if p['clicks'] is None else f'{p["clicks"]} ({p["clicks_fb"]})'} | {p['hook']} |")
    if not posts:
        L.append("| (ไม่มีโพสต์ในช่วงนี้) | | | | | | | |")
    no_ins = sum(1 for p in posts if p["views"] is None)
    if no_ins:
        L += ["", f"หมายเหตุ: {no_ins}/{len(posts)} โพสต์ไม่มี insights (ยังไม่ได้ `--fetch` / token ไม่มีสิทธิ์ / metric ไม่รองรับ) แสดง `-` ไม่เดา"]

    L += ["", "คลิกลิงก์ (FB) มาจาก Page Insights (นับเฉพาะคลิกบนโพสต์ฝั่ง FB) ใช้เทียบกับยอด Shopee ตรงๆ ไม่ได้"]

    L += ["", "## 2. A/B (hook A vs B)", "", "| variant | โพสต์ | views รวม | reactions รวม | คลิกรวม | คลิก/โพสต์ |", "|---|---|---|---|---|---|"]
    for v in ("A", "B"):
        g = [p for p in posts if p["variant"] == v]
        views = [p["views"] for p in g if p["views"] is not None]
        reacts = [p["reactions"] for p in g if p["reactions"] is not None]
        k = [p["clicks"] for p in g if p["clicks"] is not None]
        L.append(f"| {v} | {len(g)} | {_n(sum(views)) if views else '-'} | {_n(sum(reacts)) if reacts else '-'} | {sum(k) if k else '-'} | "
                 f"{f'{sum(k) / len(k):.1f}' if k else '-'} |" if g else f"| {v} | 0 | - | - | - | - |")
    other = sum(1 for p in posts if p["variant"] == "-")
    if other:
        L.append(f"\n({other} โพสต์ไม่มี variant ใน Sub ID — ก่อนเริ่ม A/B ไม่นับในตาราง)")
    L += ["", "สลับ slot รายวัน — แยกผลตามเวลาโพสต์ (คลิก/โพสต์):", "", "| slot | A | B |", "|---|---|---|"]
    for slot in sorted({p["slot"] for p in posts}):
        cells = []
        for v in ("A", "B"):
            g = [p for p in posts if p["slot"] == slot and p["variant"] == v and p["clicks"] is not None]
            cells.append(f"{sum(p['clicks'] for p in g) / len(g):.1f} (n={len(g)})" if g else "- (n=0)")
        L.append(f"| {slot} | {cells[0]} | {cells[1]} |")
    arm = {v: sum(p["clicks"] or 0 for p in posts if p["variant"] == v) for v in ("A", "B")}
    if min(arm.values()) < _MIN_PER_ARM:
        L += ["", f"คลิกต่อ variant: A={arm['A']}, B={arm['B']} — ต่ำกว่า {_MIN_PER_ARM} ต่อฝั่ง ยังสรุปว่าฝั่งไหนดีกว่าไม่ได้ (ความต่างอาจเป็น noise / ผลของสินค้า+เวลา)"]

    since = now - timedelta(days=days)
    published_reels = sum(1 for r in insights.values()
                          if r.get("kind") == "reel" and since <= datetime.fromisoformat(r["published"]) <= now)
    L += _video_section(posts, clicks, orders, now, days, published_reels)
    unmapped = sorted({c["item_id"] for c in clicks if c.get("variant") == "V" and c["item_id"] not in video_when})
    if unmapped:
        L.append(f"- คลิก -V ที่ไม่รู้เวลาโพสต์ (ยังไม่นับเป็นคนอื่น): เพิ่ม item ใน `data/reels.json` — {', '.join(unmapped)}")
    L += ["", "## 3. Shopee clicks ตาม Sub ID", "", "| Sub ID | คลิกทั้งหมด | คนอื่น (FB หลังโพสต์) |", "|---|---|---|"]
    by_sub: dict[str, list] = defaultdict(list)
    for c in clicks:
        by_sub[c["sub"]].append(c)
    for sub, cs in sorted(by_sub.items(), key=lambda kv: -len(kv[1]))[:15]:
        L.append(f"| {sub or '(ว่าง)'} | {len(cs)} | {sum(1 for c in cs if c['kind'] == 'real')} |")
    if not by_sub:
        L.append(f"| ({NA}) | - | - |" if missing else "| (ไม่มีคลิก) | 0 | 0 |")

    L += ["", "## 4. ออเดอร์", ""]
    if orders:  # ระดับ order จาก Conversion report (map ผ่าน Sub ID) — แม่นกว่านับต่อ item
        from scripts.order_attribution import summarize
        since = now - timedelta(days=days)
        win = {k: o for k, o in orders.items() if not o.get("order_time") or datetime.fromisoformat(o["order_time"]) >= since}
        s_ = summarize(win)
        L.append(f"- organic จากโพสต์ในช่วงนี้: **{s_['organic']}** order, ค่าคอม ฿{s_['commission_thb']:,.2f} "
                 f"(ไม่นับ {s_['excluded']}, ยกเลิก {s_['cancelled']})")
        for v in ("A", "B", "V"):
            e = s_["by_variant"].get(v, {"orders": 0})
            L.append(f"  - {'FB Reels (-V)' if v == 'V' else 'variant ' + v}: {e['orders']} order")
        for o in s_["non_organic"]:
            L.append(f"  - ไม่นับ {o['order_id']}: {o['reason']}")
    else:
        org, excl = orders_organic(perf, exclusions, {p["item_id"] for p in posts if p["item_id"]})
        L.append(f"- organic จากโพสต์ในช่วงนี้: **{org}** (หัก non-organic {excl} ตาม `data/report_exclusions.json`)")
    L += ["- non-organic ที่ไม่นับเสมอ: ออเดอร์ 4 ธ.ค. (cookie จากลิงก์เมาส์ที่ส่งให้เพื่อน), ออเดอร์โคมไฟ (พี่/น้องสาว)",
          "- orders มาจาก Conversion report ที่ import แล้วเท่านั้น; ยังไม่ import = 0 ไม่ได้แปลว่าไม่มีขาย"]
    return "\n".join(L) + "\n"


def run(days: int = 7, fetch: bool = False, notify: bool = False, root: Path = ROOT, now: datetime | None = None,
        daily: bool = False, usage: bool = False) -> int:
    now = now or datetime.now(TZ)
    if daily:
        days = 2  # เมื่อวาน (12:00 + 21:00) + วันนี้ถึงเวลารัน
    posts = load_posts(root, now, days)
    if fetch:
        try:
            fetch_insights(posts, root / "data" / "fb_insights.json")
        except Exception as e:  # noqa: BLE001 — ไม่ให้ report ตายเพราะ FB; ไม่ print token
            print(f"fetch insights ไม่สำเร็จ: {type(e).__name__}")
        try:
            fetch_reels(now - timedelta(days=days), root / "data" / "fb_insights.json")
        except Exception as e:  # noqa: BLE001
            print(f"fetch reels ไม่สำเร็จ: {type(e).__name__}")
    insights = _read(root / "data" / "fb_insights.json")
    md = build(posts, load_clicks(root / "click-reports", now - timedelta(days=days)),
               insights, _read(root / "data" / "performance.json"),
               _read(root / "data" / "report_exclusions.json"), days, now,
               self_ranges=_read(root / "data" / "self_clicks.json").get("ranges", []),
               orders=_read(root / "data" / "orders.json").get("orders") or None,
               coverage=click_coverage(root / "click-reports"),
               reel_times=manual_reel_times(_read(root / "data" / "reels.json"), insights),
               title="สรุปรายวัน (เมื่อวาน-วันนี้)" if daily else "รายงานรายสัปดาห์")
    reels = "\n".join(reel_section(insights, now - timedelta(days=days), now))
    if reels:
        md = md.replace("\n## 2. A/B", reels + "\n\n## 2. A/B", 1)
    if usage:
        try:
            from scripts.usage_stats import run as run_stats
            md += "\n## 5. token + เวลา (estimated/measured ดู `pipeline.py stats`)\n\n```\n" + run_stats(by="day", days=2) + "\n```\n"
        except Exception as e:  # noqa: BLE001
            md += f"\n(stats ไม่พร้อม: {type(e).__name__})\n"
    if not daily:
        try:  # ข้อเสนอ auto-tune (เขียน data/tune_pending.json เท่านั้น ไม่ apply เอง)
            from scripts import auto_tune
            prop = auto_tune.propose(auto_tune.collect(root, now), _read(root / "config" / "tune_active.json") or None)
            auto_tune.save_pending(prop, root / "data" / "tune_pending.json")
            md += "\n" + auto_tune.render(prop)
        except Exception as e:  # noqa: BLE001
            md += f"\n(auto-tune ไม่พร้อม: {type(e).__name__})\n"
    out = root / "output" / "reports" / f"{'daily' if daily else 'weekly'}-{now:%Y-%m-%d}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(out)
    if notify:
        from scripts.lifecycle import notify as _notify
        _notify("STP Picks " + ("สรุปรายวัน" if daily else "รายสัปดาห์"), notify_text(posts))
    return 0


def notify_text(posts: list[dict]) -> str:
    """ข้อความสั้นสำหรับ notification (posts ต้องผ่าน build แล้วเพื่อให้มี views/clicks)"""
    if not posts:
        return "ไม่มีโพสต์ในช่วงนี้"
    views = [p["views"] for p in posts if p.get("views") is not None]
    head = f"{len(posts)} โพสต์ | views {sum(views):,}" if views else f"{len(posts)} โพสต์ | views -"
    known = [p for p in posts if p["clicks"] is not None]
    fb = [p["fb_link_clicks"] for p in posts if p.get("fb_link_clicks") is not None]
    if fb:
        head += f" | คลิกลิงก์ FB {sum(fb)}"
    if not known:
        return head + f" | คลิก Shopee {NA}"
    ab = {v: sum(p["clicks"] for p in known if p["variant"] == v) for v in ("A", "B")}
    vid = sum(p.get("video_clicks") or 0 for p in posts)
    part = f" (ข้อมูล {len(known)}/{len(posts)} โพสต์)" if len(known) < len(posts) else ""
    return head + f" | คลิกคนอื่น {sum(p['clicks'] for p in known)}{part} (A {ab['A']} / B {ab['B']}" + (f" / Reels {vid})" if any(p.get("reel") for p in posts) else ")")
