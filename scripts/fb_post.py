"""
fb_post — ตั้งเวลาโพสต์ Facebook Page ผ่าน Graph API (default = dry-run, ไม่ยิงจริง)

Env (.env, git-ignored, chmod 600; หรือ Keychain service stp-picks-fb account FB_PAGE_TOKEN): FB_PAGE_ID, FB_PAGE_TOKEN, FB_GRAPH_VERSION (default v27.0)
FB_PAGE_TOKEN เป็น user token ได้ (scope pages_manage_posts) — ตอน --live จะขอ page token ให้เอง
ห้าม print / log token — plan ที่แสดงจะ mask เป็น "***"

Photos (multi-photo scheduled post) — อ้างอิง Page Photos + Pages API Posts docs:
  1. POST /{page}/photos  source=<file> published=false temporary=true  → photo id (ทีละรูป)
  2. POST /{page}/feed    message, attached_media=[{"media_fbid": id}] (JSON string),
                          published=false, scheduled_publish_time=<unix>, unpublished_content_type=SCHEDULED
  scheduled_publish_time ต้องอยู่ระหว่าง 10 นาที - 30 วันจากตอนยิง

Reels — อ้างอิง Reels Publishing API (/{page}/video_reels):
  1. POST graph /{page}/video_reels upload_phase=start → video_id
  2. POST rupload.facebook.com/video-upload/{ver}/{video_id}  headers offset=0, file_size
  3. POST graph /{page}/video_reels upload_phase=finish video_id video_state=SCHEDULED
     scheduled_publish_time description
  หมายเหตุ: docs ยืนยัน video_state=SCHEDULED แต่ยังไม่เจอตัวอย่าง scheduled_publish_time บน finish
  → ทดสอบ live ครั้งแรกกับ 1 Reel แล้วเช็คใน Meta Business Suite

Usage:
    python3 scripts/fb_post.py photos --package output/ready-to-post/2026-12-14_1200-hoco-gps
    python3 scripts/fb_post.py reel --package <dir> --video <file.mp4> [--time 20:30] [--date YYYY-MM-DD]
    เพิ่ม --live เพื่อยิงจริง (ต้องได้ OK จาก STP ก่อน)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Bangkok")
GRAPH = "https://graph.facebook.com"
RUPLOAD = "https://rupload.facebook.com"
MIN_LEAD = timedelta(minutes=10)
MAX_LEAD = timedelta(days=30)
_PKG_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})_(\d{2})(\d{2})-")


def load_env(path: Path = Path(".env")) -> dict[str, str]:
    """อ่าน .env แบบง่าย (KEY=VALUE) — env จริงของ process ชนะไฟล์"""
    env: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("FB_PAGE_ID", "FB_PAGE_TOKEN", "FB_GRAPH_VERSION"):
        if os.environ.get(k):
            env[k] = os.environ[k]
    if not env.get("FB_PAGE_TOKEN") and sys.platform == "darwin":  # fallback Keychain: security add-generic-password -s stp-picks-fb -a FB_PAGE_TOKEN -w
        try:
            r = subprocess.run(["security", "find-generic-password", "-s", "stp-picks-fb", "-a", "FB_PAGE_TOKEN", "-w"],
                               capture_output=True, text=True, timeout=10, check=False)
            if r.returncode == 0 and r.stdout.strip():
                env["FB_PAGE_TOKEN"] = r.stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            pass
    return env


def mask_secrets(text: str, token: str = "") -> str:
    """ตัด token ออกจากข้อความ error: exception ของ requests มี URL ที่มี access_token อยู่"""
    text = re.sub(r"access_token=[^&\s'\")]+", "access_token=***", str(text))
    return text.replace(token, "***") if token else text


def package_time(pkg: Path, override_hhmm: str | None = None, override_date: str | None = None) -> datetime:
    m = _PKG_RE.match(pkg.name)
    if not m:
        raise ValueError(f"ชื่อ package ไม่ใช่ YYYY-MM-DD_HHMM-*: {pkg.name}")
    hh, mm = (override_hhmm.split(":") if override_hhmm else (m.group(2), m.group(3)))
    day = override_date or m.group(1)  # Reels เลื่อนวันได้ (slot 20:30 ว่างถัดไป) — ยังผ่าน check_window
    return datetime.fromisoformat(f"{day}T{int(hh):02d}:{int(mm):02d}").replace(tzinfo=TZ)


def check_window(when: datetime, now: datetime | None = None) -> None:
    now = now or datetime.now(TZ)
    if not (now + MIN_LEAD <= when <= now + MAX_LEAD):
        raise ValueError(f"scheduled time {when.isoformat()} ต้องอยู่ระหว่าง 10 นาที - 30 วันจากตอนนี้")


def _caption(pkg: Path) -> str:
    post = pkg / "post.json"
    if post.exists():
        cap = json.loads(post.read_text(encoding="utf-8")).get("caption")
        if cap:
            return cap
    return (pkg / "caption.txt").read_text(encoding="utf-8").strip()


def reel_caption(pkg: Path) -> str:
    """caption ของ Reels = caption โพสต์รูป แต่ลิงก์เป็นลิงก์ -V (Sub ID แยกช่อง) — fail closed ถ้าไม่มี/ผิดรูปแบบ"""
    from scripts.sub_id import sub_id_problem
    try:
        prod = json.loads((pkg / "product.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError(f"อ่าน product.json ไม่ได้: {pkg}") from None
    vlink, vsub = str(prod.get("video_affiliate_link") or ""), str(prod.get("video_sub_id") or "")
    if not vlink:
        raise ValueError("ไม่มี video_affiliate_link (ลิงก์ -V) — รัน offer_snippet.py --week แล้ว paste/apply ก่อน")
    problem = sub_id_problem(vsub, str(prod.get("item_id", "")), video=True)
    if problem:
        raise ValueError(f"video_sub_id ใช้ไม่ได้: {problem}")
    cap = _caption(pkg)
    photo_link = str(prod.get("affiliate_link") or "")
    if not photo_link or photo_link not in cap:
        raise ValueError("caption ไม่มีลิงก์โพสต์รูปให้แทนด้วยลิงก์ -V — รัน pipeline.py lint-caption --sync ก่อน")
    return cap.replace(photo_link, vlink)


# Graph API ปักตะกร้าไม่ได้ แต่ FB detect affiliate link ใน caption แล้วขึ้นปุ่ม "ปรับแต่ง" → STP กด 1 tap
# ป้าย AI: photos ใส่ผ่าน API (is_ai_generated) ทันทีหลังสร้าง; reel ยังไม่ได้ทดสอบ → ให้ STP ใส่เอง
# ห้ามแก้โพสต์ผ่าน API หลัง STP ปักตะกร้าแล้ว (ทดสอบ 10 ธ.ค.: ตะกร้าหายหลังแก้)
MANUAL_TODO = {"photos": [], "reel": ["shopee_basket", "ai_label"]}


def _image_order(pkg: Path) -> list[Path]:
    """ลำดับรูปตาม post.json image_paths (ลำดับที่ QA เลือก) ถ้าไม่มีใช้ชื่อไฟล์ใน annotated/"""
    post = pkg / "post.json"
    if post.exists():
        paths = json.loads(post.read_text(encoding="utf-8")).get("image_paths") or []
        files = [pkg / x for x in paths]
        if files and all(f.exists() for f in files):
            return files
    return sorted((pkg / "annotated").glob("*.png")) + sorted((pkg / "annotated").glob("*.jpg"))


def record_scheduled(pkg: Path, kind: str, fb_id: str) -> None:
    """บันทึก id ลง post.json + รายการที่ STP ต้องทำเอง (check-ready จะเตือนจนกว่าจะ manual-done)"""
    post = pkg / "post.json"
    data = json.loads(post.read_text(encoding="utf-8")) if post.exists() else {}
    data.setdefault("fb_scheduled", {})[kind] = fb_id
    data.pop("fb_pending", None)
    data["fb_manual_pending"] = list(MANUAL_TODO[kind])
    post.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def set_pending(pkg: Path, on: bool) -> None:
    post = pkg / "post.json"
    data = json.loads(post.read_text(encoding="utf-8")) if post.exists() else {}
    if on:
        data["fb_pending"] = datetime.now(TZ).isoformat(timespec="seconds")
    else:
        data.pop("fb_pending", None)
    post.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def already_scheduled(pkg: Path, kind: str) -> str | None:
    """คืน fb id ถ้า pack นี้ถูกตั้งเวลาด้วย kind นี้แล้ว (กัน retry โพสต์ซ้ำ)"""
    post = pkg / "post.json"
    if not post.exists():
        return None
    return (json.loads(post.read_text(encoding="utf-8")).get("fb_scheduled") or {}).get(kind)


def _record_created(pkg: Path, fb_id: str) -> None:
    """บันทึก id พร้อมตั้ง "ป้าย AI ค้าง" ไว้ก่อน: process ตายก่อนติดป้าย รอบหน้าจะรู้ว่าต้องติดซ้ำ"""
    record_scheduled(pkg, "photos", fb_id)
    mark_ai_label(pkg, done=False)


def mark_ai_label(pkg: Path, done: bool) -> None:
    """ป้าย AI ค้าง = อยู่ใน fb_manual_pending + fb_ai_label_pending; ติดแล้วถอดออก"""
    post = pkg / "post.json"
    data = json.loads(post.read_text(encoding="utf-8"))
    pending = [x for x in data.get("fb_manual_pending", []) if x != "ai_label"]
    if done:
        data.pop("fb_ai_label_pending", None)
    else:
        data["fb_ai_label_pending"] = True
        pending.append("ai_label")
    if pending:
        data["fb_manual_pending"] = pending
    else:
        data.pop("fb_manual_pending", None)
    post.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def manual_pending(dirs: list[Path]) -> list[str]:
    out = []
    for d in dirs:
        for post in sorted(d.glob("*/post.json")) if d.exists() else []:
            if json.loads(post.read_text(encoding="utf-8")).get("fb_manual_pending"):
                out.append(post.parent.name)
    return out


def _require_link(pkg: Path) -> None:
    """caption ต้องมี affiliate link — FB detect link แล้วขึ้นปุ่ม "ปรับแต่ง" ให้ปักตะกร้าได้ 1 tap"""
    post = pkg / "post.json"
    link = json.loads(post.read_text(encoding="utf-8")).get("affiliate_link") if post.exists() else None
    if not link:
        raise ValueError(f"ไม่มี affiliate_link ใน {post}")
    if link not in _caption(pkg):
        raise ValueError(f"caption ไม่มี affiliate link {link} — รัน pipeline.py lint-caption --sync ก่อน")


POST_TIMES = ("12:00", "19:30")   # image posts สูงสุด 2/วัน (Reel 20:30 แยก)
ALLOWED_TIMES = ("12:00", "19:30", "21:00")   # 19:30 = slot เย็นทางเลือกแทน 21:00 (จำนวนต่อวันยังสูงสุด 2)
REPOST_DAYS = 14                  # ห้ามโพสต์สินค้าเดิม / caption เดิมซ้ำภายใน 14 วัน
_PKG_DIRS = (Path("output/ready-to-post"), Path("output/scheduled"), Path("output/published"))
_PUBLISHED_INDEX = Path("output/published_index.json")


def _norm_caption(text: str) -> str:
    """เทียบ caption โดยตัดบรรทัดพิกัด/ช่องว่าง (link ต่างกันแต่เนื้อเดิม = ซ้ำ)"""
    lines = [l.strip() for l in (text or "").splitlines() if l.strip() and not l.strip().startswith("พิกัด")]
    return "\n".join(lines)


def _as_ids(v) -> list[str]:
    """--replaces รับ id เดียว (str) หรือหลาย id (list); ว่าง/None = ไม่มี"""
    if not v:
        return []
    return [str(x) for x in ([v] if isinstance(v, str) else v) if x]


def _find_replaced_pack(replaces: str, dirs: tuple[Path, ...]) -> Path | None:
    """หา pack เก่าที่ post.json fb_scheduled.photos == replaces (ใช้กับ --replaces เท่านั้น)"""
    for d in dirs:
        for post in sorted(d.glob("*/post.json")) if d.exists() else []:
            try:
                data = json.loads(post.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if str((data.get("fb_scheduled") or {}).get("photos") or "") == replaces:
                return post.parent
    return None


def check_posting_rules(pkg: Path, dirs: tuple[Path, ...] = _PKG_DIRS,
                        published_index: Path = _PUBLISHED_INDEX, replaces: str | list[str] | None = None) -> list[str]:
    """คืนรายการ error: เวลาไม่ใช่ 12:00/21:00, วันนั้นมี image post ครบ 2 แล้ว, สินค้า/caption ซ้ำใน 14 วัน

    replaces = fb post id เดิม (หนึ่งหรือหลาย id) ที่โพสต์นี้มาแทน: ข้ามเฉพาะ pack เก่าที่ถือ id เหล่านั้น
    (นับวัน/สินค้าซ้ำ/caption ซ้ำ); id ไหนไม่พบ pack = error (fail closed) ; ไม่ส่ง replaces = พฤติกรรมเดิมทุกอย่าง
    """
    errors: list[str] = []
    skips: set[Path] = set()
    for rid in _as_ids(replaces):
        found_pack = _find_replaced_pack(rid, dirs)
        if found_pack is None:
            errors.append(f"--replaces {rid}: ไม่พบ pack ที่ตั้งเวลาด้วย post id นี้")
        else:
            skips.add(found_pack.resolve())
    m = _PKG_RE.match(pkg.name)
    if not m:
        return [f"ชื่อ package ไม่ใช่ YYYY-MM-DD_HHMM-*: {pkg.name}"]
    day, hhmm = m.group(1), f"{m.group(2)}:{m.group(3)}"
    if hhmm not in ALLOWED_TIMES:
        errors.append(f"image post ต้องเป็น {'/'.join(ALLOWED_TIMES)} (ได้ {hhmm})")
    me = json.loads((pkg / "post.json").read_text(encoding="utf-8")) if (pkg / "post.json").exists() else {}
    try:
        from scripts.sub_id import sub_id_problem
        prod = json.loads((pkg / "product.json").read_text(encoding="utf-8"))
        problem = sub_id_problem(str(prod.get("sub_id", "")), str(prod.get("item_id", "")))
    except (OSError, ValueError):
        problem = "อ่าน product.json ไม่ได้"
    if problem:
        errors.append(f"Sub ID ไม่มี item ID ที่ตรงกัน: {problem}")
    my_item, my_cap = str(me.get("item_id") or ""), _norm_caption(_caption(pkg))
    target = datetime.fromisoformat(day).date()
    same_day = 0
    for d in dirs:
        for other in sorted(d.glob("*")) if d.exists() else []:
            om = _PKG_RE.match(other.name)
            if other.resolve() == pkg.resolve() or not om or not (other / "post.json").exists():
                continue
            if other.resolve() in skips:
                continue  # pack เก่าที่ถูกแทนด้วยโพสต์นี้
            od = datetime.fromisoformat(om.group(1)).date()
            if od == target:
                same_day += 1
            if abs((od - target).days) < REPOST_DAYS:
                o = json.loads((other / "post.json").read_text(encoding="utf-8"))
                if my_item and str(o.get("item_id") or "") == my_item:
                    errors.append(f"สินค้าเดียวกันโพสต์ไปแล้วใน {REPOST_DAYS} วัน: {other.name}")
                if my_cap and _norm_caption(o.get("caption") or "") == my_cap:
                    errors.append(f"caption ซ้ำกับ {other.name} ภายใน {REPOST_DAYS} วัน")
    if same_day >= len(POST_TIMES):
        errors.append(f"{day} มี image post ครบ {len(POST_TIMES)} แล้ว")
    if published_index.exists() and my_item:
        for e in json.loads(published_index.read_text(encoding="utf-8")):
            pd = e.get("posted_date")
            if str(e.get("item_id")) == my_item and pd and abs((datetime.fromisoformat(pd).date() - target).days) < REPOST_DAYS:
                errors.append(f"สินค้าเดียวกันโพสต์ไปแล้ว {pd} (published_index)")
    return sorted(set(errors))


def page_day_count(session, token: str, page_id: str, version: str, when: datetime,
                   exclude_id: str | list[str] | None = None) -> int:
    """นับโพสต์รูป (ไม่นับ video/Reels) ที่ตั้งเวลาไว้บน Page วันเดียวกัน — กันเกิน 2/วันจากที่ตั้งมือ

    exclude_id (--replaces, หนึ่งหรือหลาย id) = ไม่นับโพสต์เก่าเหล่านั้น; ทุก id ต้องเจอในโพสต์วันเดียวกันบน Page ไม่งั้น raise (fail closed)
    """
    r = session.get(f"{GRAPH}/{version}/{page_id}/scheduled_posts",
                    params={"fields": "id,scheduled_publish_time,attachments{type}", "limit": 100, "access_token": token},
                    timeout=30).json()
    if "error" in r or "data" not in r:  # fail-closed: ถ้านับไม่ได้ ห้ามปล่อยผ่าน guard 2 โพสต์/วัน
        raise RuntimeError("อ่าน scheduled_posts ไม่ได้ (guard 2 โพสต์/วัน): " + json.dumps(r.get("error", r), ensure_ascii=False)[:200])
    n = 0
    excl = set(_as_ids(exclude_id))
    found: set[str] = set()
    for p in r["data"]:
        t = p.get("scheduled_publish_time")
        types = [a.get("type") for a in (p.get("attachments") or {}).get("data", [])]
        if t and datetime.fromtimestamp(int(t), TZ).date() == when.date() and "video_inline" not in types:
            if str(p.get("id")) in excl:
                found.add(str(p.get("id")))
                continue
            n += 1
    if excl - found:
        raise RuntimeError(f"--replaces {sorted(excl - found)}: ไม่พบโพสต์นี้ใน scheduled_posts ของ Page วันที่ {when.date()}")
    return n


def photo_plan(pkg: Path, page_id: str, version: str, now: datetime | None = None) -> dict:
    images = _image_order(pkg)
    if not images:
        raise ValueError(f"ไม่มีรูปใน {pkg}/annotated")
    when = package_time(pkg)
    check_window(when, now)
    _require_link(pkg)
    base = f"{GRAPH}/{version}/{page_id}"
    return {
        "kind": "photos",
        "package": pkg.name,
        "scheduled_local": when.isoformat(),
        "scheduled_publish_time": int(when.timestamp()),
        "uploads": [{"url": f"{base}/photos", "file": str(p),
                     "data": {"published": "false", "temporary": "true"}} for p in images],
        "feed": {"url": f"{base}/feed", "data": {
            "message": _caption(pkg),
            "published": "false",
            "scheduled_publish_time": str(int(when.timestamp())),
            "unpublished_content_type": "SCHEDULED",
        }},
    }


def reel_plan(pkg: Path, video: Path, page_id: str, version: str, hhmm: str = "20:30",
              now: datetime | None = None, day: str | None = None) -> dict:
    if not video.exists():
        raise ValueError(f"ไม่พบไฟล์ video: {video}")
    when = package_time(pkg, hhmm, day)
    check_window(when, now)
    base = f"{GRAPH}/{version}/{page_id}/video_reels"
    return {
        "kind": "reel",
        "package": pkg.name,
        "video": str(video),
        "file_size": video.stat().st_size,
        "scheduled_local": when.isoformat(),
        "scheduled_publish_time": int(when.timestamp()),
        "start": {"url": base, "data": {"upload_phase": "start"}},
        "upload": {"url": f"{RUPLOAD}/video-upload/{version}/<video_id>"},
        "finish": {"url": base, "data": {
            "upload_phase": "finish",
            "video_state": "SCHEDULED",
            "scheduled_publish_time": str(int(when.timestamp())),
            "description": reel_caption(pkg),
        }},
    }


def _post(session, url: str, token: str, **kw) -> dict:
    data = dict(kw.pop("data", {}))
    data["access_token"] = token
    r = session.post(url, data=data, timeout=120, **kw)
    body = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in body:
        # error ของ Graph ไม่มี token อยู่แล้ว แต่กันไว้อีกชั้น
        raise RuntimeError(json.dumps(body.get("error", body), ensure_ascii=False).replace(token, "***"))
    return body


def resolve_page_token(session, token: str, page_id: str, version: str) -> str:
    """FB_PAGE_TOKEN เป็น user token ก็ได้: ขอ page token ของ page_id (read-only) ถ้าได้ใช้อันนั้น"""
    r = session.get(f"{GRAPH}/{version}/{page_id}", params={"fields": "access_token", "access_token": token}, timeout=30)
    body = r.json() if r.content else {}
    if getattr(r, "status_code", 200) >= 400 or "error" in body:  # ห้าม fallback เงียบๆ ไปใช้ user token
        raise RuntimeError("ขอ page token ไม่ได้: " + json.dumps(body.get("error", body), ensure_ascii=False)[:200].replace(token, "***"))
    return body.get("access_token") or token


def find_scheduled_by_caption(session, token: str, page_id: str, version: str, caption: str) -> str | None:
    """หาโพสต์ที่ตั้งเวลาไว้แล้วบน Page ด้วย caption (กัน retry สร้างซ้ำหลัง timeout)"""
    r = session.get(f"{GRAPH}/{version}/{page_id}/scheduled_posts",
                    params={"fields": "message", "limit": 100, "access_token": token}, timeout=30).json()
    if "error" in r or "data" not in r:
        raise RuntimeError("อ่าน scheduled_posts ไม่ได้: " + json.dumps(r.get("error", r), ensure_ascii=False)[:200])
    want = _norm_caption(caption)
    return next((p["id"] for p in r["data"] if _norm_caption(p.get("message", "")) == want), None)


def _ai_label_url(plan: dict, post_id: str) -> str:
    return plan["feed"]["url"].rsplit("/", 2)[0] + "/" + post_id


def set_ai_label(session, url: str, token: str) -> dict:
    """ใส่ป้าย AI ให้โพสต์ที่มี id แล้ว; error/timeout คืน {"ai_label": False, "ai_label_error": ...} ไม่ raise"""
    try:
        ai = _post(session, url, token, data={"is_ai_generated": "true"})
        return {"ai_label": bool(ai.get("success", False))}
    except (RuntimeError, OSError) as e:  # OSError = requests timeout/connection
        return {"ai_label": False, "ai_label_error": str(e).replace(token, "***")}


def run_photos(plan: dict, token: str, session, on_created=None, on_pending=None) -> dict:
    ids = []
    for up in plan["uploads"]:
        with open(up["file"], "rb") as f:
            ids.append(_post(session, up["url"], token, data=up["data"], files={"source": f})["id"])
    data = dict(plan["feed"]["data"])
    data["attached_media"] = json.dumps([{"media_fbid": i} for i in ids])
    if on_pending:  # ทำเครื่องหมายก่อนยิง feed: ถ้า timeout หลัง FB รับแล้ว retry จะตรวจ scheduled_posts ก่อน
        on_pending()
    post = _post(session, plan["feed"]["url"], token, data=data)
    if on_created:  # บันทึก post id ทันที ก่อนติดป้าย AI (retry ต้องไม่สร้างโพสต์ซ้ำ)
        on_created(post["id"])
    # ป้าย AI: ยืนยันจาก Business Suite 10 ธ.ค. ว่าป้ายขึ้น; API อ่านค่ากลับไม่ได้
    return {"photo_ids": ids, "post": post, **set_ai_label(session, _ai_label_url(plan, post["id"]), token)}


def run_reel(plan: dict, token: str, session) -> dict:
    video_id = _post(session, plan["start"]["url"], token, data=plan["start"]["data"])["video_id"]
    url = plan["upload"]["url"].replace("<video_id>", video_id)
    with open(plan["video"], "rb") as f:
        r = session.post(url, data=f, timeout=600, headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(plan["file_size"])})
    if r.status_code >= 400:
        raise RuntimeError(f"rupload HTTP {r.status_code}")
    data = dict(plan["finish"]["data"], video_id=video_id)
    return {"video_id": video_id, "finish": _post(session, plan["finish"]["url"], token, data=data)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Schedule Facebook Page posts (dry-run by default)")
    sub = ap.add_subparsers(dest="kind", required=True)
    ph = sub.add_parser("photos")
    ph.add_argument("--package", required=True)
    ph.add_argument("--replaces", action="append", default=None, metavar="FB_POST_ID",
                    help="fb post id เดิมที่โพสต์ใหม่นี้มาแทน (ใส่ซ้ำได้หลาย id): ข้าม guard วัน/สินค้าซ้ำ/นับ 2 โพสต์ เฉพาะโพสต์เก่าที่ระบุ (ไม่ลบ/แก้โพสต์เก่า)")
    rl = sub.add_parser("reel")
    rl.add_argument("--package", required=True)
    rl.add_argument("--video", required=True)
    rl.add_argument("--time", default="20:30")
    rl.add_argument("--date", default=None, help="YYYY-MM-DD เลื่อนวัน Reels (default = วันของ package)")
    for p in (ph, rl):
        p.add_argument("--live", action="store_true", help="ยิงจริง (ต้องได้ OK จาก STP)")
        p.add_argument("--accept-stale-stock", action="store_true",
                       help="ยอมรับข้อมูลสต็อกเก่า/ไม่มี (ใช้หลัง STP เช็คหน้าร้านเอง; ของหมดข้ามไม่ได้)")
    al = sub.add_parser("ai-label", help="ติดป้าย AI ซ้ำเฉพาะโพสต์ที่สร้างแล้ว (ใช้ id เดิมใน post.json ไม่สร้างโพสต์ใหม่)")
    al.add_argument("--package", required=True)
    al.add_argument("--live", action="store_true", help="ยิงจริง (ต้องได้ OK จาก STP)")
    ec = sub.add_parser("edit-caption", help="แก้ caption โพสต์ที่ตั้งเวลาไว้ให้ตรง pack (dry-run default, log before/after)")
    ec.add_argument("--package", required=True)
    ec.add_argument("--live", action="store_true", help="ยิงจริง (ต้องได้ OK จาก STP)")
    md = sub.add_parser("manual-done", help="STP ปักตะกร้าแล้ว → ล้าง fb_manual_pending")
    md.add_argument("--package", required=True)
    args = ap.parse_args(argv)
    if args.kind == "manual-done":
        post = Path(args.package) / "post.json"
        data = json.loads(post.read_text(encoding="utf-8"))
        data.pop("fb_manual_pending", None)
        post.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"ok": True, "package": Path(args.package).name}, ensure_ascii=False))
        return 0

    env = load_env()
    page_id = env.get("FB_PAGE_ID", "<FB_PAGE_ID>")
    version = env.get("FB_GRAPH_VERSION", "v27.0")
    pkg = Path(args.package)
    if args.kind == "edit-caption":
        return _edit_caption(pkg, env, page_id, version, args.live)
    if args.kind == "ai-label":
        return _retry_ai_label(pkg, env, page_id, version, args.live)
    try:
        plan = (photo_plan(pkg, page_id, version) if args.kind == "photos"
                else reel_plan(pkg, Path(args.video), page_id, version, args.time, day=args.date))
        prev = already_scheduled(pkg, args.kind)
        if prev:
            hint = f" — ป้าย AI ค้าง ใช้ ai-label --package {pkg} --live" if _label_pending(pkg) else ""
            raise ValueError(f"pack นี้ตั้งเวลา {args.kind} แล้ว (fb id {prev}) ห้ามโพสต์ซ้ำ{hint}")
        if args.kind == "photos":
            rule_errors = check_posting_rules(pkg, replaces=args.replaces)
            if rule_errors:
                raise ValueError("; ".join(rule_errors))
    except ValueError as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        return 1

    from scripts.release_gate import live_blockers
    blockers = live_blockers(pkg, args.kind, accept_stale=args.accept_stale_stock)
    if args.live and blockers:
        print(json.dumps({"ok": False, "error": "; ".join(blockers)}, ensure_ascii=False))
        return 1
    if not args.live:
        print(json.dumps({"ok": True, "dry_run": True, "live_blockers": blockers,
                          "token_set": bool(env.get("FB_PAGE_TOKEN")), "plan": plan},
                         ensure_ascii=False, indent=2))
        return 0

    token = env.get("FB_PAGE_TOKEN")
    if not token or "FB_PAGE_ID" not in env:
        print(json.dumps({"ok": False, "error": "ต้องมี FB_PAGE_ID และ FB_PAGE_TOKEN ใน .env"}, ensure_ascii=False))
        return 1
    import requests
    with requests.Session() as s:
        try:
            token = resolve_page_token(s, token, page_id, version)
            if args.kind == "photos" and json.loads((pkg / "post.json").read_text(encoding="utf-8")).get("fb_pending"):
                found = find_scheduled_by_caption(s, token, page_id, version, _caption(pkg))
                if found:  # request ก่อนหน้าสำเร็จแต่ response หาย -> บันทึก id แล้วหยุด ไม่สร้างซ้ำ
                    _record_created(pkg, found)
                    raise RuntimeError(f"พบโพสต์ที่ตั้งเวลาไว้แล้ว (fb id {found}) บันทึกลง post.json แล้ว ไม่สร้างซ้ำ; ติดป้าย AI: ai-label --package {pkg} --live")
            if args.kind == "photos":
                when = datetime.fromtimestamp(plan["scheduled_publish_time"], TZ)
                n = page_day_count(s, token, page_id, version, when, exclude_id=args.replaces)
                if n >= len(POST_TIMES):
                    raise RuntimeError(f"Page มีโพสต์รูปตั้งเวลาวันที่ {when.date()} แล้ว {n} โพสต์ (สูงสุด {len(POST_TIMES)})")
            res = (run_photos(plan, token, s, on_created=lambda i: _record_created(pkg, i),
                              on_pending=lambda: set_pending(pkg, True))
                   if args.kind == "photos" else run_reel(plan, token, s))
        except (RuntimeError, OSError) as e:  # OSError = requests timeout/connection
            print(json.dumps({"ok": False, "error": mask_secrets(e, token)}, ensure_ascii=False))
            return 1
    fb_id = res["post"]["id"] if args.kind == "photos" else res["video_id"]
    if args.kind != "photos":
        record_scheduled(pkg, args.kind, fb_id)  # photos บันทึกไปแล้วใน on_created
    elif not res.get("ai_label"):
        print(json.dumps({"ok": True, "post_id": fb_id, "ai_label": False, "error": res.get("ai_label_error"),
                          "todo": f"โพสต์สร้างแล้ว ห้ามสร้างซ้ำ; ติดป้าย AI ใหม่: fb_post.py ai-label --package {pkg} --live"},
                         ensure_ascii=False, indent=2))
        return 2
    else:
        mark_ai_label(pkg, done=True)
    print(json.dumps({"ok": True, "result": res,
                      "todo_stp": "เปิดโพสต์ใน Business Suite แล้วกด ปรับแต่ง (ปักตะกร้า) — ทำรวดเดียวทุกโพสต์ที่ค้าง แล้วรัน "
                                  f"fb_post.py manual-done --package {pkg}"}, ensure_ascii=False, indent=2))
    return 0


def _label_pending(pkg: Path) -> bool:
    post = pkg / "post.json"
    return bool(post.exists() and json.loads(post.read_text(encoding="utf-8")).get("fb_ai_label_pending"))


def _retry_ai_label(pkg: Path, env: dict, page_id: str, version: str, live: bool) -> int:
    post_id = already_scheduled(pkg, "photos")
    if not post_id:
        print(json.dumps({"ok": False, "error": "ไม่มี fb_scheduled.photos ใน post.json — ไม่มีโพสต์ให้ติดป้าย"}, ensure_ascii=False))
        return 1
    url = f"{GRAPH}/{version}/{post_id}"
    if not live:
        print(json.dumps({"ok": True, "dry_run": True, "post_id": post_id, "url": url}, ensure_ascii=False))
        return 0
    token = env.get("FB_PAGE_TOKEN")
    if not token or "FB_PAGE_ID" not in env:
        print(json.dumps({"ok": False, "error": "ต้องมี FB_PAGE_ID และ FB_PAGE_TOKEN ใน .env"}, ensure_ascii=False))
        return 1
    import requests
    with requests.Session() as s:
        try:
            page_token = resolve_page_token(s, token, page_id, version)
        except (RuntimeError, OSError) as e:
            print(json.dumps({"ok": False, "error": mask_secrets(e, token)}, ensure_ascii=False))
            return 1
        res = set_ai_label(s, url, page_token)
    mark_ai_label(pkg, done=res["ai_label"])
    print(json.dumps({"ok": res["ai_label"], "post_id": post_id, **res}, ensure_ascii=False))
    return 0 if res["ai_label"] else 2


_EDIT_LOG = Path("output/logs/fb_edit.jsonl")


def _edit_caption(pkg: Path, env: dict, page_id: str, version: str, live: bool) -> int:
    """แก้ caption โพสต์ที่ตั้งเวลาไว้ให้ตรงกับ pack (dry-run default; log before/after; ห้ามแก้ถ้าไม่มี affiliate link)"""
    post_id = already_scheduled(pkg, "photos")
    if not post_id:
        print(json.dumps({"ok": False, "error": "ไม่มี fb_scheduled.photos ใน post.json"}, ensure_ascii=False))
        return 1
    try:
        _require_link(pkg)
    except ValueError as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        return 1
    new = _caption(pkg)
    if not live:
        print(json.dumps({"ok": True, "dry_run": True, "post_id": post_id, "new_caption": new}, ensure_ascii=False, indent=2))
        return 0
    token = env.get("FB_PAGE_TOKEN")
    if not token or "FB_PAGE_ID" not in env:
        print(json.dumps({"ok": False, "error": "ต้องมี FB_PAGE_ID และ FB_PAGE_TOKEN ใน .env"}, ensure_ascii=False))
        return 1
    import requests
    with requests.Session() as s:
        try:
            token = resolve_page_token(s, token, page_id, version)
            cur = s.get(f"{GRAPH}/{version}/{post_id}", params={"fields": "message,is_published", "access_token": token}, timeout=30).json()
            if "error" in cur:
                raise RuntimeError(json.dumps(cur["error"], ensure_ascii=False).replace(token, "***"))
            if cur.get("is_published"):
                raise RuntimeError("โพสต์ publish ไปแล้ว ไม่แก้ผ่าน API")
            if cur.get("message") == new:
                print(json.dumps({"ok": True, "post_id": post_id, "unchanged": True}, ensure_ascii=False))
                return 0
            _post(s, f"{GRAPH}/{version}/{post_id}", token, data={"message": new})
        except (RuntimeError, OSError) as e:
            print(json.dumps({"ok": False, "error": mask_secrets(e, token)}, ensure_ascii=False))
            return 1
    _EDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with _EDIT_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"at": datetime.now(TZ).isoformat(timespec="seconds"), "package": pkg.name, "post_id": post_id,
                            "before": cur.get("message"), "after": new}, ensure_ascii=False) + "\n")
    print(json.dumps({"ok": True, "post_id": post_id, "edited": True}, ensure_ascii=False))
    return 0


def _entry() -> None:
    raise SystemExit(main())


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from scripts.run_log import run_logged
    run_logged("fb_post", _entry)
