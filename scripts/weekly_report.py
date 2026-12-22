"""weekly_report — รายงานรายสัปดาห์ภาษาไทย -> output/reports/weekly-<date>.md

รวม: FB insights (views/reactions/comments ต่อโพสต์) + Shopee clicks ตาม Sub ID (click-reports/*.csv)
     + A/B (Sub ID suffix -A/-B, slot 12:00 vs 21:00) + orders (หัก non-organic ตาม data/report_exclusions.json)
- sample เล็ก: รายงานแสดงจำนวนโพสต์/คลิกเสมอ และไม่สรุป significance
- FB fetch เป็น GET เท่านั้น, fail-soft ต่อโพสต์; token อ่านจาก .env ไม่เขียนลง cache/report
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
_PKG_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})_(\d{2})(\d{2})-")
_SUB_COL = ("sub_id", "sub id", "subid")
VIDEO_CREDITS = 50  # Google Flow credit ต่อคลิป (STP 11 ธ.ค.) — override ได้ด้วย product.json "video_credits"
VIDEO_SLOT = (20, 30)  # Reel 20:30 วันเดียวกับ pack (ตั้งแต่ 22 ธ.ค. 2026)
VIDEO_SLOT_OLD = (22, 0)  # pack ก่อน 22 ธ.ค. 2026 โพสต์ Reel 22:00 — report ย้อนหลังต้องเทียบเวลาเดิม
VIDEO_SLOT_CHANGE = date(2026, 12, 22)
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


def fetch_insights(posts: list[dict], cache: Path = INSIGHTS_CACHE, session=None, env: dict | None = None) -> dict:
    """GET insights ต่อโพสต์ -> cache; โพสต์ที่ fail ข้าม (ไม่เดา). คืน cache ทั้งก้อน"""
    from scripts.fb_post import GRAPH, load_env, resolve_page_token
    import requests
    env = env or load_env()
    ver, pid = env.get("FB_GRAPH_VERSION", "v27.0"), env["FB_PAGE_ID"]
    s = session or requests.Session()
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


def _video_section(posts: list[dict], clicks: list[dict], orders: dict | None, now: datetime, days: int) -> list[str]:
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
        L.append(f"| รูป {v} | {len(g)} | {sum(p['clicks'] for p in g)} | {ord_by[v]} |")
    L.append(f"| FB Reels (-V) | {len(reels)} | {vclicks} (ทั้งหมด {vall}) | {ord_by['V']} |")
    credits = sum(p["video_credits"] for p in reels)
    if reels:
        per_click = f"{credits / vclicks:,.0f}" if vclicks else "-"
        per_order = f"{credits / ord_by['V']:,.0f}" if ord_by["V"] else "-"
        L += ["", f"ต้นทุนวิดีโอ: {len(reels)} คลิป x ~{credits / len(reels):.0f} = **{credits:,.0f} Flow credits** | "
              f"credits ต่อคลิก {per_click} | credits ต่อ order {per_order}",
              "(sample เล็ก อ่านเป็นทิศทาง; คลิกต่อคลิปวิดีโอเทียบกับรูปได้หยาบๆ เพราะ reach คนละแบบ)"]
    else:
        L += ["", "(ยังไม่มี Reels ที่ตั้งเวลาด้วยลิงก์ -V ในช่วงนี้)"]
    L.append("- Shopee Video: ติดสินค้าในแอป Shopee ยอดนับในระบบ Shopee เอง (ไม่มี Sub ID) — ดูใน Shopee Affiliate > รายงาน ไม่รวมในตารางนี้")
    return L


def _n(v) -> str:
    return "-" if v is None else f"{v:,}"


def build(posts: list[dict], clicks: list[dict], insights: dict, perf: dict, exclusions: dict,
          days: int, now: datetime, title: str = "รายงานรายสัปดาห์", self_ranges: list[dict] | None = None,
          orders: dict | None = None) -> str:
    when_by_item = {p["item_id"]: p["when"] for p in posts if p["item_id"]}
    video_when = {p["item_id"]: p["video_when"] for p in posts if p["item_id"] and p.get("reel")}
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
        ins = insights.get(p["fb_id"] or "", {})
        p["views"], p["reactions"], p["comments"] = ins.get("views"), ins.get("reactions"), ins.get("comments")
    start = (now - timedelta(days=days)).strftime("%d %b")
    L = [f"# STP Picks — {title} ({start} - {now.strftime('%d %b %Y')})", "",
         f"> sample: **{len(posts)} โพสต์**, **{len(clicks)} คลิก** — เล็กมาก อ่านเป็นทิศทาง ไม่ใช่ข้อสรุป (ไม่ได้ทดสอบ significance)",
         f"> คลิกแยกประเภท: คนอื่น(FB หลังโพสต์) **{kinds['real']}** | ก่อนโพสต์ {kinds['pre']} | referrer อื่น/ไม่มี pack {kinds['other']} | ช่วงที่ STP ระบุเอง {kinds['self']}"
         " — ตารางด้านล่างนับเฉพาะ \"คนอื่น\"; ไม่มี IP/device จึงเป็น heuristic ไม่ใช่ข้อเท็จจริง", ""]
    L += ["## 1. ต่อโพสต์", "", "| วัน/เวลา | v | สินค้า | views | reactions | คลิก คนอื่น (ทั้งหมด) | hook |", "|---|---|---|---|---|---|---|"]
    for p in posts:
        L.append(f"| {p['when']:%d/%m} {p['slot']} | {p['variant']} | {p['name']} | {_n(p['views'])} | {_n(p['reactions'])} | "
                 f"{p['clicks']} ({p['clicks_fb']}) | {p['hook']} |")
    if not posts:
        L.append("| (ไม่มีโพสต์ในช่วงนี้) | | | | | | |")
    no_ins = sum(1 for p in posts if p["views"] is None)
    if no_ins:
        L += ["", f"หมายเหตุ: {no_ins}/{len(posts)} โพสต์ไม่มี insights (ยังไม่ได้ `--fetch` / token ไม่มีสิทธิ์ / metric ไม่รองรับ) แสดง `-` ไม่เดา"]

    L += ["", "## 2. A/B (hook A vs B)", "", "| variant | โพสต์ | views รวม | reactions รวม | คลิกรวม | คลิก/โพสต์ |", "|---|---|---|---|---|---|"]
    for v in ("A", "B"):
        g = [p for p in posts if p["variant"] == v]
        views = [p["views"] for p in g if p["views"] is not None]
        reacts = [p["reactions"] for p in g if p["reactions"] is not None]
        ck = sum(p["clicks"] for p in g)
        L.append(f"| {v} | {len(g)} | {_n(sum(views)) if views else '-'} | {_n(sum(reacts)) if reacts else '-'} | {ck} | "
                 f"{ck / len(g):.1f} |" if g else f"| {v} | 0 | - | - | 0 | - |")
    other = sum(1 for p in posts if p["variant"] == "-")
    if other:
        L.append(f"\n({other} โพสต์ไม่มี variant ใน Sub ID — ก่อนเริ่ม A/B ไม่นับในตาราง)")
    L += ["", "สลับ slot รายวัน — แยกผลตามเวลาโพสต์ (คลิก/โพสต์):", "", "| slot | A | B |", "|---|---|---|"]
    for slot in sorted({p["slot"] for p in posts}):
        cells = []
        for v in ("A", "B"):
            g = [p for p in posts if p["slot"] == slot and p["variant"] == v]
            cells.append(f"{sum(p['clicks'] for p in g) / len(g):.1f} (n={len(g)})" if g else "- (n=0)")
        L.append(f"| {slot} | {cells[0]} | {cells[1]} |")
    arm = {v: sum(p["clicks"] for p in posts if p["variant"] == v) for v in ("A", "B")}
    if min(arm.values()) < _MIN_PER_ARM:
        L += ["", f"คลิกต่อ variant: A={arm['A']}, B={arm['B']} — ต่ำกว่า {_MIN_PER_ARM} ต่อฝั่ง ยังสรุปว่าฝั่งไหนดีกว่าไม่ได้ (ความต่างอาจเป็น noise / ผลของสินค้า+เวลา)"]

    L += _video_section(posts, clicks, orders, now, days)
    L += ["", "## 3. Shopee clicks ตาม Sub ID", "", "| Sub ID | คลิกทั้งหมด | คนอื่น (FB หลังโพสต์) |", "|---|---|---|"]
    by_sub: dict[str, list] = defaultdict(list)
    for c in clicks:
        by_sub[c["sub"]].append(c)
    for sub, cs in sorted(by_sub.items(), key=lambda kv: -len(kv[1]))[:15]:
        L.append(f"| {sub or '(ว่าง)'} | {len(cs)} | {sum(1 for c in cs if c['kind'] == 'real')} |")
    if not by_sub:
        L.append("| (ไม่มีคลิก) | 0 | 0 |")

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
    md = build(posts, load_clicks(root / "click-reports", now - timedelta(days=days)),
               _read(root / "data" / "fb_insights.json"), _read(root / "data" / "performance.json"),
               _read(root / "data" / "report_exclusions.json"), days, now,
               self_ranges=_read(root / "data" / "self_clicks.json").get("ranges", []),
               orders=_read(root / "data" / "orders.json").get("orders") or None,
               title="สรุปรายวัน (เมื่อวาน-วันนี้)" if daily else "รายงานรายสัปดาห์")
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
    ab = {v: sum(p["clicks"] for p in posts if p["variant"] == v) for v in ("A", "B")}
    vid = sum(p.get("video_clicks", 0) for p in posts)
    return (f"{len(posts)} โพสต์ | views {sum(views):,}" if views else f"{len(posts)} โพสต์ | views -") + \
        f" | คลิกคนอื่น {sum(p['clicks'] for p in posts)} (A {ab['A']} / B {ab['B']}" + (f" / Reels {vid})" if any(p.get("reel") for p in posts) else ")")
