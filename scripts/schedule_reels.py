"""
schedule_reels — ตั้งเวลา FB Reel จาก folder คลิปที่เสร็จแล้ว + ติดป้าย AI ในคำสั่งเดียว

    python3 scripts/schedule_reels.py                          # dry-run ทุก folder ใน 2-ready (ไม่ใช้ network ไม่เขียนไฟล์)
    python3 scripts/schedule_reels.py <folder...>              # dry-run เฉพาะ folder
    python3 scripts/schedule_reels.py <folder...> --live       # ยิงจริง (ต้องได้ OK จาก STP + ระบุ folder เอง)

folder = <YYYY-MM-DD>-<ชื่อ>/ มี final.mp4 + caption-reel.txt (บรรทัดสุดท้าย = ลิงก์ -V)
วันโพสต์มาจากชื่อ folder, เวลา default 12:00 (--time)

กันโพสต์ซ้ำ: ก่อนยิงเขียน fb-reel.json ใน folder; มีไฟล์นี้แล้ว = ไม่สร้างใหม่เด็ดขาด
(ถ้ารอบก่อนล้มกลางทาง ให้เช็ค Business Suite ก่อน แล้วค่อยลบ fb-reel.json เอง)

ทำไม่ได้ผ่าน API (ต้องเช็คเอง): ตะกร้า Shopee ของ Reel, สต็อกสินค้า
"""

from __future__ import annotations

import argparse
import fcntl
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import fb_post
from scripts.caption_lint import EMOJI_RE
from scripts.video_ingest import check, probe

DEFAULT_ROOT = Path("output/reels-drive/2-ready")
LOCK_FILE = Path("output/logs/schedule_reels.lock")
VIDEO_NAME = "final.mp4"
CAPTION_NAME = "caption-reel.txt"
STATE_NAME = "fb-reel.json"
DEFAULT_TIME = "12:00"
_FOLDER_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-.+$")
_LINK_RE = re.compile(r"https://s\.shopee\.co\.th/\S+")


def read_state(folder: Path) -> dict | None:
    """None = ยังไม่เคยยิง; ไฟล์เสีย = ถือว่าเคยยิง (fail closed)"""
    path = folder / STATE_NAME
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_state(folder: Path, data: dict) -> None:
    (folder / STATE_NAME).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_caption(folder: Path) -> str:
    path = folder / CAPTION_NAME
    if not path.is_file():
        raise ValueError(f"ไม่มี {CAPTION_NAME}")
    caption = path.read_text(encoding="utf-8").strip()
    links = _LINK_RE.findall(caption)
    if len(links) != 1:
        raise ValueError(f"{CAPTION_NAME} ต้องมีลิงก์ Shopee 1 ลิงก์ (เจอ {len(links)})")
    if caption.splitlines()[-1].strip() != links[0]:
        raise ValueError(f"ลิงก์ต้องอยู่บรรทัดสุดท้ายของ {CAPTION_NAME}")
    if EMOJI_RE.search(caption):
        raise ValueError("caption มี emoji")
    return caption


def build_plan(folder: Path, page_id: str, version: str, hhmm: str = DEFAULT_TIME,
               now: datetime | None = None, prober=probe) -> dict:
    """ตรวจ folder แบบ offline แล้วคืน plan ที่ fb_post.run_reel ใช้ได้; ไม่ผ่าน = ValueError"""
    match = _FOLDER_RE.match(folder.name)
    if not folder.is_dir() or not match:
        raise ValueError("ไม่ใช่ folder รูปแบบ <YYYY-MM-DD>-<ชื่อ>")
    state = read_state(folder)
    if state is not None:
        done = state.get("video_id") if state.get("scheduled") else None
        raise ValueError(f"ตั้งแล้ว video id {done} (ไม่สร้างซ้ำ)" if done else
                         f"มี {STATE_NAME} ค้างจากรอบก่อน เช็ค Business Suite ก่อนแล้วค่อยลบไฟล์")
    video = folder / VIDEO_NAME
    if not video.is_file():
        raise ValueError(f"ไม่มี {VIDEO_NAME}")
    caption = load_caption(folder)
    problems = check(prober(video))
    if problems:
        raise ValueError("; ".join(problems))
    when = datetime.fromisoformat(f"{match.group(1)}T{hhmm}").replace(tzinfo=fb_post.TZ)
    fb_post.check_window(when, now)
    base = f"{fb_post.GRAPH}/{version}/{page_id}/video_reels"
    return {
        "video": str(video),
        "file_size": video.stat().st_size,
        "scheduled_local": when.isoformat(),
        "start": {"url": base, "data": {"upload_phase": "start"}},
        "upload": {"url": f"{fb_post.RUPLOAD}/video-upload/{version}/<video_id>"},
        "finish": {"url": base, "data": {
            "upload_phase": "finish",
            "video_state": "SCHEDULED",
            "scheduled_publish_time": str(int(when.timestamp())),
            "description": caption,
            "is_ai_generated": "true",
        }},
    }


def build_plans(folders: list[Path], page_id: str, version: str, hhmm: str = DEFAULT_TIME,
                now: datetime | None = None, prober=probe) -> list[tuple[Path, dict | None, str]]:
    """คืน [(folder, plan | None, ปัญหา)]; กันลิงก์ซ้ำและวันซ้ำภายในรอบเดียวกัน"""
    rows: list[tuple[Path, dict | None, str]] = []
    seen_links: dict[str, str] = {}
    seen_days: dict[str, str] = {}
    for folder in dict.fromkeys(folders):
        try:
            plan = build_plan(folder, page_id, version, hhmm, now, prober)
            link = _LINK_RE.findall(plan["finish"]["data"]["description"])[0]
            day = plan["scheduled_local"][:10]
            if link in seen_links:
                raise ValueError(f"ลิงก์ซ้ำกับ {seen_links[link]}")
            if day in seen_days:
                raise ValueError(f"วันซ้ำกับ {seen_days[day]}")
            seen_links[link] = seen_days[day] = folder.name
            rows.append((folder, plan, ""))
        except Exception as exc:  # noqa: BLE001 - folder เดียวพังต้องไม่ล้มทั้งรอบ
            rows.append((folder, None, str(exc)))
    return rows


def read_back(session, token: str, version: str, video_id: str) -> str:
    """อ่านสถานะคลิปจาก Page (read-only); อ่านไม่ได้ไม่ถือว่าตั้งเวลาล้ม"""
    try:
        body = session.get(f"{fb_post.GRAPH}/{version}/{video_id}", timeout=30,
                           params={"fields": "status", "access_token": token}).json()
        phase = (body.get("status") or {}).get("publishing_phase") or {}
        return str(phase.get("publish_status") or phase.get("status") or "อ่านสถานะไม่ได้")
    except (OSError, ValueError):
        return "อ่านสถานะไม่ได้"


def schedule(folder: Path, plan: dict, session, token: str, version: str) -> str:
    """ยิงจริง 1 folder; เขียน fb-reel.json ก่อนยิง เพื่อไม่ให้รอบถัดไปสร้างซ้ำ"""
    state = {"started_at": datetime.now(fb_post.TZ).isoformat(timespec="seconds"),
             "scheduled_local": plan["scheduled_local"], "scheduled": False}
    write_state(folder, state)
    result = fb_post.run_reel(plan, token, session)
    state["video_id"] = result["video_id"]
    if not result["finish"].get("success"):
        write_state(folder, state)
        raise RuntimeError(f"Facebook ไม่ยืนยันการตั้งเวลา video id {result['video_id']}")
    state["scheduled"] = True
    write_state(folder, state)
    return result["video_id"]


def run_live(rows: list[tuple[Path, dict | None, str]], env: dict, session) -> list[tuple[Path, bool, str]]:
    page_id, version = env["FB_PAGE_ID"], env.get("FB_GRAPH_VERSION", "v27.0")
    user_token = token = env["FB_PAGE_TOKEN"]
    out: list[tuple[Path, bool, str]] = []
    try:
        token = fb_post.resolve_page_token(session, token, page_id, version)
    except (RuntimeError, OSError) as exc:
        return [(f, False, fb_post.mask_secrets(exc, token)) for f, _, _ in rows]
    for folder, plan, why in rows:
        if plan is None:
            out.append((folder, False, why))
            continue
        try:
            video_id = schedule(folder, plan, session, token, version)
            status = read_back(session, token, version, video_id)
            out.append((folder, True, f"{plan['scheduled_local'][:16]} video id {video_id} ({status})"))
        except Exception as exc:  # noqa: BLE001
            # error อาจมีได้ทั้ง page token และ token ต้นทางจาก .env
            text = fb_post.mask_secrets(f"{type(exc).__name__}: {exc}", token)
            out.append((folder, False, fb_post.mask_secrets(text, user_token)))
    return out


def report(rows: list[tuple[Path, bool, str]], live: bool) -> list[str]:
    passed = sum(1 for _, ok, _ in rows if ok)
    lines = [f"schedule-reels {'LIVE' if live else 'dry-run (ไม่ยิง FB)'}: ผ่าน {passed}/{len(rows)}"]
    lines += [f"  {'OK  ' if ok else 'FAIL'} {folder.name} - {' '.join(text.split())[:200]}" for folder, ok, text in rows]
    if live:
        lines.append("STP เช็คในแอป Facebook: ตะกร้า Shopee + ป้าย AI ของ Reel (API อ่านกลับไม่ได้)")
    else:
        lines.append("ยิงจริง: ระบุ folder + --live (ต้องได้ OK จาก STP); ตะกร้าและสต็อกยังต้องเช็คเอง")
    return lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="*", type=Path)
    ap.add_argument("--time", default=DEFAULT_TIME, help=f"HH:MM (default {DEFAULT_TIME})")
    ap.add_argument("--live", action="store_true", help="ตั้งเวลาจริงบน Facebook (ต้องได้ OK จาก STP)")
    args = ap.parse_args(argv)

    if args.live and not args.folders:
        print("--live ต้องระบุ folder เอง (กันยิงทั้งคิวโดยไม่ตั้งใจ)")
        return 1
    folders = args.folders or sorted(p for p in DEFAULT_ROOT.glob("*") if p.is_dir())
    if not folders:
        print(f"ไม่พบ folder ใน {DEFAULT_ROOT}")
        return 1

    env = fb_post.load_env()
    page_id, version = env.get("FB_PAGE_ID", "<FB_PAGE_ID>"), env.get("FB_GRAPH_VERSION", "v27.0")
    if not args.live:
        rows = build_plans(folders, page_id, version, args.time)
        done = [(f, plan is not None, why or f"พร้อม ตั้ง {plan['scheduled_local'][:16]} ป้าย AI") for f, plan, why in rows]
        print("\n".join(report(done, False)))
        return 0 if all(ok for _, ok, _ in done) else 1

    if not env.get("FB_PAGE_TOKEN") or "FB_PAGE_ID" not in env:
        print("ต้องมี FB_PAGE_ID และ FB_PAGE_TOKEN ใน .env")
        return 1
    import requests

    LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOCK_FILE.open("w") as lock, requests.Session() as session:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("schedule-reels: มีอีกรอบกำลังรันอยู่")
            return 1
        done = run_live(build_plans(folders, page_id, version, args.time), env, session)
    print("\n".join(report(done, True)))
    return 0 if all(ok for _, ok, _ in done) else 1


if __name__ == "__main__":
    raise SystemExit(main())
