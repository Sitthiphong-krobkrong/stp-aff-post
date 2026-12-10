"""
fb_post — ตั้งเวลาโพสต์ Facebook Page ผ่าน Graph API (default = dry-run, ไม่ยิงจริง)

Env (.env, git-ignored, chmod 600): FB_PAGE_ID, FB_PAGE_TOKEN, FB_GRAPH_VERSION (default v27.0)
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
    python3 scripts/fb_post.py reel --package <dir> --video <file.mp4> [--time 22:00]
    เพิ่ม --live เพื่อยิงจริง (ต้องได้ OK จาก STP ก่อน)
"""

from __future__ import annotations

import argparse
import json
import os
import re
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
    return env


def package_time(pkg: Path, override_hhmm: str | None = None) -> datetime:
    m = _PKG_RE.match(pkg.name)
    if not m:
        raise ValueError(f"ชื่อ package ไม่ใช่ YYYY-MM-DD_HHMM-*: {pkg.name}")
    hh, mm = (override_hhmm.split(":") if override_hhmm else (m.group(2), m.group(3)))
    return datetime.fromisoformat(f"{m.group(1)}T{int(hh):02d}:{int(mm):02d}").replace(tzinfo=TZ)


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


# Graph API ปักตะกร้าไม่ได้ แต่ FB detect affiliate link ใน caption แล้วขึ้นปุ่ม "ปรับแต่ง" → STP กด 1 tap
# ป้าย AI: photos ใส่ผ่าน API (is_ai_generated) ทันทีหลังสร้าง; reel ยังไม่ได้ทดสอบ → ให้ STP ใส่เอง
# ห้ามแก้โพสต์ผ่าน API หลัง STP ปักตะกร้าแล้ว (ทดสอบ 10 ธ.ค.: ตะกร้าหายหลังแก้)
MANUAL_TODO = {"photos": ["shopee_basket"], "reel": ["shopee_basket", "ai_label"]}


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
    data["fb_manual_pending"] = list(MANUAL_TODO[kind])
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


def reel_plan(pkg: Path, video: Path, page_id: str, version: str, hhmm: str = "22:00",
              now: datetime | None = None) -> dict:
    if not video.exists():
        raise ValueError(f"ไม่พบไฟล์ video: {video}")
    when = package_time(pkg, hhmm)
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
            "description": _caption(pkg),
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
    return body.get("access_token") or token


def run_photos(plan: dict, token: str, session) -> dict:
    ids = []
    for up in plan["uploads"]:
        with open(up["file"], "rb") as f:
            ids.append(_post(session, up["url"], token, data=up["data"], files={"source": f})["id"])
    data = dict(plan["feed"]["data"])
    data["attached_media"] = json.dumps([{"media_fbid": i} for i in ids])
    post = _post(session, plan["feed"]["url"], token, data=data)
    # ใส่ป้าย AI ทันที ก่อน STP ปักตะกร้า (ยืนยันจาก Business Suite 10 ธ.ค. ว่าป้ายขึ้น; API อ่านค่ากลับไม่ได้)
    url = plan["feed"]["url"].rsplit("/", 2)[0] + "/" + post["id"]
    ai = _post(session, url, token, data={"is_ai_generated": "true"})
    return {"photo_ids": ids, "post": post, "ai_label": ai.get("success", False)}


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


def main() -> int:
    ap = argparse.ArgumentParser(description="Schedule Facebook Page posts (dry-run by default)")
    sub = ap.add_subparsers(dest="kind", required=True)
    ph = sub.add_parser("photos")
    ph.add_argument("--package", required=True)
    rl = sub.add_parser("reel")
    rl.add_argument("--package", required=True)
    rl.add_argument("--video", required=True)
    rl.add_argument("--time", default="22:00")
    for p in (ph, rl):
        p.add_argument("--live", action="store_true", help="ยิงจริง (ต้องได้ OK จาก STP)")
    md = sub.add_parser("manual-done", help="STP ปักตะกร้าแล้ว → ล้าง fb_manual_pending")
    md.add_argument("--package", required=True)
    args = ap.parse_args()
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
    try:
        plan = (photo_plan(pkg, page_id, version) if args.kind == "photos"
                else reel_plan(pkg, Path(args.video), page_id, version, args.time))
    except ValueError as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        return 1

    if not args.live:
        print(json.dumps({"ok": True, "dry_run": True, "token_set": bool(env.get("FB_PAGE_TOKEN")), "plan": plan},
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
            res = run_photos(plan, token, s) if args.kind == "photos" else run_reel(plan, token, s)
        except RuntimeError as e:
            print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
            return 1
    fb_id = res["post"]["id"] if args.kind == "photos" else res["video_id"]
    record_scheduled(pkg, args.kind, fb_id)
    print(json.dumps({"ok": True, "result": res,
                      "todo_stp": "เปิดโพสต์ใน Business Suite แล้วกด ปรับแต่ง (ปักตะกร้า) — ทำรวดเดียวทุกโพสต์ที่ค้าง แล้วรัน "
                                  f"fb_post.py manual-done --package {pkg}"}, ensure_ascii=False, indent=2))
    return 0


def _entry() -> None:
    raise SystemExit(main())


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from scripts.run_log import run_logged
    run_logged("fb_post", _entry)
