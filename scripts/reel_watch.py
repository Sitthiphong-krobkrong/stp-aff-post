"""reel_watch — คลิปที่ STP ลากลง folder -> FB Reel ตั้งเวลา 20:30 อัตโนมัติ (Google Flow ยังต้อง gen มือ: ไม่มี API)

Flow ต่อคลิป (idempotent; launchd เรียกซ้ำเมื่อ folder เปลี่ยน + ทุก 15 นาที):
  1. ข้ามไฟล์ที่ยังคัดลอกไม่เสร็จ (size/mtime ยังเปลี่ยน)
  2. ffprobe QA (video_ingest.check) -> ไม่ผ่านแจ้ง STP แล้วจบ (ไม่ retry ซ้ำจนกว่าไฟล์จะเปลี่ยน)
  3. จับคู่ pack จากชื่อไฟล์ (product_type / slug ของ pack / item_id); ไม่เจอแต่มี pack video_recommended
     ที่ยังไม่มี Reel เพียงตัวเดียว ใช้ตัวนั้น; กำกวม = ไม่เดา แจ้ง STP
  4. transcode 1080x1920 -> output/shopee-video/<date>-<slug>.mp4 + <pack>/video.mp4
     เขียน .shopee.txt เสมอ; ตั้ง product.json reel_planned=true (ให้ offer_snippet --week/--videos ใส่ลิงก์ -V)
  5. ไม่มีลิงก์ -V -> ห้ามโพสต์ แจ้ง STP พร้อมคำสั่ง copy-paste (สร้าง snippet ให้แล้ว); รอบถัดไปไปต่อเอง
  6. มี -V -> reel_caption (guard เดิมของ fb_post) + caption lint -> เขียน .facebook.txt
  7. หา slot 20:30 ว่างถัดไป -> fb_post.py reel (dry-run เสมอ; --live เมื่อ REEL_AUTO_LIVE=1 ใน .env หรือ --live)
  8. ntfy แจ้งผล (ไม่ส่งลิงก์/token)

Usage:
    python3 scripts/reel_watch.py [--live] [--dir <folder>] [--dry]      # --dry = ไม่เขียนอะไร/ไม่ยิง FB แค่รายงาน
Env: REEL_VIDEO_DIR (default ~/Desktop/Personal/video-aff), REEL_AUTO_LIVE=1 (เปิดตั้งเวลาจริง)
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.caption_lint import lint_caption  # noqa: E402
from scripts.video_ingest import check, probe  # noqa: E402

TZ = ZoneInfo("Asia/Bangkok")
DEFAULT_DIR = Path.home() / "Desktop" / "Personal" / "video-aff"
EXTS = {".mp4", ".mov", ".m4v"}
STABLE_S = 45           # ไฟล์ต้องไม่ถูกแก้อย่างน้อยเท่านี้ (กันอ่านไฟล์ที่ยังคัดลอก/ดาวน์โหลดไม่เสร็จ)
REEL_HHMM = "20:30"
MIN_LEAD = timedelta(minutes=15)   # เผื่อกว่า fb_post (10 นาที)
SEARCH_DAYS = 28
MAX_ATTEMPTS = 3
STATE_FILE = Path("output/.handoff/reel_watch.json")
OUT_DIR = Path("output/shopee-video")
TERMINAL = {"rejected", "scheduled", "duplicate", "failed"}
_SLUG_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{4}-(.+)$")


# ---------- helpers ----------

def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9฀-๿]", "", (s or "").lower())


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def clip_key(p: Path) -> str:
    return f"{p.name}:{p.stat().st_size}"


def list_clips(folder: Path, now: float | None = None) -> tuple[list[Path], list[Path]]:
    """(พร้อมใช้, ยังไม่นิ่ง) — ข้ามไฟล์ซ่อน/.crdownload"""
    now = now or time.time()
    ready, unstable = [], []
    if not folder.is_dir():
        return ready, unstable
    for p in sorted(folder.iterdir()):
        if p.name.startswith(".") or p.suffix.lower() not in EXTS or not p.is_file():
            continue
        (ready if now - p.stat().st_mtime >= STABLE_S else unstable).append(p)
    return ready, unstable


def pack_dirs(root: Path) -> list[Path]:
    out = []
    for sub in ("scheduled", "ready-to-post"):
        out += sorted((root / sub).glob("*/product.json")) if (root / sub).exists() else []
    out += sorted((root / "research" / "01-scrapes").glob("prepare-*/*/product.json"))
    return [p.parent for p in out]


def pack_slug(pack: Path) -> str:
    m = _SLUG_RE.match(pack.name)
    return m.group(1) if m else ""


def pack_date(pack: Path, prod: dict) -> date | None:
    d = prod.get("target_post_date") or pack.name[:10]
    try:
        return date.fromisoformat(str(d)[:10])
    except ValueError:
        return None


def has_reel(pack: Path) -> bool:
    post = pack / "post.json"
    return bool(post.exists() and (_read(post).get("fb_scheduled") or {}).get("reel"))


# ---------- matching ----------

def match_pack(clip: Path, packs: list[Path], today: date) -> tuple[Path | None, str]:
    """คืน (pack, reason) — reason: name | single_candidate | ambiguous | none"""
    stem = _norm(clip.stem)
    digits = re.sub(r"\D", "", clip.stem)
    scored: list[tuple[int, Path]] = []
    cands = []
    for pk in packs:
        try:
            prod = _read(pk / "product.json")
        except (OSError, ValueError):
            continue
        d = pack_date(pk, prod)
        if d is None or d < today - timedelta(days=1):
            continue                      # pack เก่าเกินไป ไม่ใช่เป้าหมายของ Reel ใหม่
        score = 0
        iid = str(prod.get("item_id") or "")
        if iid and len(iid) >= 6 and iid in digits:
            score += 3
        for tok in (_norm(pack_slug(pk)), _norm(str(prod.get("product_type") or ""))):
            if len(tok) >= 4 and tok in stem:
                score += 2
        if score:
            scored.append((score, pk))
        if (prod.get("video_recommended") or prod.get("reel_planned")) and not has_reel(pk) \
                and not (pk / "video.mp4").exists():
            cands.append(pk)
    if scored:
        scored.sort(key=lambda x: -x[0])
        top = [pk for sc, pk in scored if sc == scored[0][0]]
        # pack เดียวกันอาจซ้ำใน ready-to-post/prepare (ชื่อต่างกัน) — ถือเป็นกำกวมเพื่อความปลอดภัย
        return (top[0], "name") if len(top) == 1 else (None, "ambiguous")
    if len(cands) == 1:
        return cands[0], "single_candidate"
    return None, "none"


# ---------- slot ----------

def reel_days_taken(packs: list[Path]) -> set[date]:
    taken = set()
    for pk in packs:
        post = pk / "post.json"
        if not post.exists():
            continue
        data = _read(post)
        if (data.get("fb_scheduled") or {}).get("reel"):
            d = data.get("fb_reel_date") or pk.name[:10]
            try:
                taken.add(date.fromisoformat(str(d)))
            except ValueError:
                pass
    return taken


def next_free_slot(pack_day: date, taken: set[date], now: datetime | None = None) -> date | None:
    """วัน 20:30 ว่างถัดไปที่ไม่ก่อนวัน pack, ยังไม่ผ่าน (เผื่อ lead) และไม่เกินหน้าต่าง FB 30 วัน"""
    now = now or datetime.now(TZ)
    d = max(pack_day, now.date())
    for _ in range(SEARCH_DAYS):
        when = datetime.fromisoformat(f"{d.isoformat()}T{REEL_HHMM}").replace(tzinfo=TZ)
        if d not in taken and when >= now + MIN_LEAD:
            return d
        d += timedelta(days=1)
    return None


# ---------- captions ----------

def _pack_caption(pack: Path) -> str:
    post = pack / "post.json"
    cap = _read(post).get("caption") if post.exists() else ""
    if not cap and (pack / "caption.txt").exists():
        cap = (pack / "caption.txt").read_text(encoding="utf-8")
    return (cap or "").strip()


def shopee_text(pack: Path, prod: dict) -> str:
    """CAPTION สั้น (hook + hashtag, ไม่ใส่ลิงก์: Shopee Video ไม่ใช้ Sub ID) / SEARCH / LINK ตามรูปแบบไฟล์เดิม"""
    lines = [l.strip() for l in _pack_caption(pack).splitlines() if l.strip()]
    hook = lines[0] if lines else str(prod.get("product_name") or prod.get("name") or "")
    tags = next((l for l in reversed(lines) if l.startswith("#")), "#STPPicks")
    tags = " ".join(t for t in tags.split() if t.lower() != "#shopeeaffiliate") or "#STPPicks"
    shop, item = str(prod.get("shop_id") or ""), str(prod.get("item_id") or "")
    link = f"https://shopee.co.th/product/{shop}/{item}" if shop and item else ""
    return f"CAPTION:\n{hook} {tags}\n\nSEARCH:\n{prod.get('name') or prod.get('product_name') or ''}\n\nLINK:\n{link}\n"


def facebook_text(pack: Path) -> tuple[str | None, str]:
    """(caption Reel พร้อมลิงก์ -V หรือ None, เหตุผล: ok | no_link | lint:<codes> | error:<msg>)"""
    from scripts.fb_post import reel_caption
    try:
        prod = _read(pack / "product.json")
        if not prod.get("video_affiliate_link"):
            return None, "no_link"
        cap = reel_caption(pack)
    except ValueError as e:
        return None, f"error:{e}"
    errs = lint_caption(cap, str(prod["video_affiliate_link"]))
    if errs:
        return None, "lint:" + ",".join(c for c, _ in errs)
    return cap, "ok"


# ---------- external calls (แยกไว้ให้ test mock) ----------

def transcode(src: Path, dst: Path) -> None:
    """1080x1920 h264 aac faststart (ภาพ 9:16 อยู่แล้ว: scale ขึ้นแล้ว crop ส่วนเกินเล็กน้อย)"""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.stem + ".tmp.mp4")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src),
         "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
         "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(tmp)],
        check=True, timeout=900)
    tmp.replace(dst)


def run_fb(pack: Path, video: Path, day: date, live: bool) -> dict:
    cmd = [sys.executable, "scripts/fb_post.py", "reel", "--package", str(pack), "--video", str(video),
           "--time", REEL_HHMM, "--date", day.isoformat()] + (["--live"] if live else [])
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=1800)
    out = r.stdout
    try:
        return json.loads(out[out.index("{"):])
    except ValueError:
        return {"ok": False, "error": (r.stderr or out or "fb_post ไม่คืน JSON")[-300:]}


def make_link_snippet() -> str:
    """รัน offer_snippet --videos (เขียนไฟล์ local เท่านั้น ไม่ยิงเน็ต) คืนคำสั่ง pbcopy ที่พิมพ์ออกมา"""
    r = subprocess.run([sys.executable, "scripts/offer_snippet.py", "--videos", "30"],
                       cwd=ROOT, capture_output=True, text=True, timeout=120)
    line = next((l for l in r.stdout.splitlines() if l.startswith("pbcopy <")), "")
    return line or "python3 scripts/offer_snippet.py --videos 30"


def send(title: str, msg: str) -> None:
    from scripts import notify
    notify.notify(title, msg, tags="clapper")


def auto_live() -> bool:
    from scripts.notify import load_env_value
    return load_env_value("REEL_AUTO_LIVE") == "1"


# ---------- main flow ----------

def _drive_done(pack: Path, entry: dict) -> None:
    """คลิปลงแล้ว = pack นี้ทำ Reel เสร็จ -> ย้ายโฟลเดอร์บน Drive ไป _done/ (fail-soft, ไม่บล็อก flow)"""
    if entry.get("drive_done"):
        return
    try:
        from scripts.drive_sync import mark_done
        entry["drive_done"] = bool(mark_done(pack.name)["ok"])
    except Exception:  # noqa: BLE001
        pass


def _notify_once(entry: dict, event: str, title: str, msg: str, dry: bool) -> None:
    if event in entry.setdefault("notified", []):
        return
    print(f"[notify] {title}: {msg}")
    if not dry:
        send(title, msg)
        entry["notified"].append(event)


def process(clip: Path, entry: dict, root: Path, live: bool, dry: bool, today: date | None = None,
            now: datetime | None = None) -> dict:
    """ขยับสถานะของคลิป 1 ไฟล์ไปให้ไกลที่สุดเท่าที่ทำได้; คืน entry (mutate in place)"""
    today = today or datetime.now(TZ).date()
    entry.setdefault("file", clip.name)
    if entry.get("status") in TERMINAL:
        return entry

    info = probe(clip)
    errs = check(info)
    if errs:
        entry["status"] = "rejected"
        _notify_once(entry, "rejected", "Reel: คลิปไม่ผ่าน QA", f"{clip.name}: " + "; ".join(errs)
                     + " — gen ใหม่หรือแก้ไฟล์ (ชื่อ/ขนาดใหม่ = ตรวจใหม่)", dry)
        return entry

    packs = pack_dirs(root)
    pack, why = (Path(entry["pack"]), "state") if entry.get("pack") else match_pack(clip, packs, today)
    if pack is None:
        entry["status"] = "unmatched"
        hint = "ชื่อไฟล์กำกวม (ตรง pack มากกว่า 1)" if why == "ambiguous" else "ไม่พบ pack ที่ตรงและไม่มี candidate เดียวให้เดา"
        _notify_once(entry, "unmatched", "Reel: จับคู่ pack ไม่ได้",
                     f"{clip.name}: {hint} — ตั้งชื่อไฟล์ให้มี product_type หรือ slug ของ pack เช่น wall-shelf.mp4 แล้วลากลง folder ใหม่", dry)
        return entry
    entry["pack"], entry["match"] = str(pack), why
    if has_reel(pack):
        entry["status"] = "duplicate"
        _notify_once(entry, "duplicate", "Reel: pack นี้ตั้งเวลา Reel แล้ว",
                     f"{clip.name} -> {pack.name} มี Reel อยู่แล้ว ไม่โพสต์ซ้ำ", dry)
        return entry

    prod = _read(pack / "product.json")
    day_s = pack.name[:10]
    out_name = f"{day_s}-{pack_slug(pack) or _norm(str(prod.get('product_type') or 'clip'))}"
    out = root / "shopee-video" / f"{out_name}.mp4"
    if dry:
        entry["status"] = "would_stage"
        print(f"[dry] {clip.name} -> {pack.name} ({why}) -> {out}")
        return entry

    # stage: transcode + copy เข้า pack + captions + reel_planned
    if not out.exists() or out.stat().st_mtime < clip.stat().st_mtime:
        transcode(clip, out)
    shutil.copy2(out, pack / "video.mp4")
    (root / "shopee-video" / f"{out_name}.shopee.txt").write_text(shopee_text(pack, prod), encoding="utf-8")
    if not prod.get("reel_planned"):
        prod["reel_planned"] = True
        _write(pack / "product.json", prod)
    entry["out"] = str(out)
    _drive_done(pack, entry)

    cap, reason = facebook_text(pack)
    if cap is None and reason == "no_link":
        entry["status"] = "need_link"
        cmd = make_link_snippet()
        msg = (f"{pack.name}: คลิปพร้อมแต่ยังไม่มีลิงก์ -V (ไม่โพสต์) ทำ 3 ขั้น: "
               f"1) {cmd}  2) paste ใน Console ของ affiliate.shopee.co.th  3) python3 scripts/offer_apply.py "
               "— หลังนั้น watcher ตั้ง Reel ให้เอง")
        _notify_once(entry, "need_link", "Reel: ต้องสร้างลิงก์ -V", msg, dry)
        return entry
    if cap is None:
        entry["status"] = "blocked"
        _notify_once(entry, "blocked:" + reason[:40], "Reel: caption ไม่ผ่าน", f"{pack.name}: {reason}", dry)
        return entry
    (root / "shopee-video" / f"{out_name}.facebook.txt").write_text(cap + "\n", encoding="utf-8")

    taken = reel_days_taken(packs)
    pd = pack_date(pack, prod) or today
    day = next_free_slot(pd, taken, now)
    if day is None:
        entry["status"] = "blocked"
        _notify_once(entry, "no_slot", "Reel: ไม่มี slot 20:30 ว่าง", f"{pack.name}: ใน {SEARCH_DAYS} วันข้างหน้าเต็ม", dry)
        return entry

    res = run_fb(pack, out, day, live)
    entry["slot"] = day.isoformat()
    if not res.get("ok"):
        entry["attempts"] = entry.get("attempts", 0) + 1
        entry["status"] = "failed" if entry["attempts"] >= MAX_ATTEMPTS else "retry"
        entry["error"] = str(res.get("error", ""))[:300]
        _notify_once(entry, f"fail{entry['attempts']}", "Reel: ตั้งเวลาไม่สำเร็จ", f"{pack.name}: {entry['error']}", dry)
        return entry
    if not live:
        entry["status"] = "ready"
        cmd = (f"python3 scripts/fb_post.py reel --package {pack} --video {out} --time {REEL_HHMM} "
               f"--date {day.isoformat()} --live")
        _notify_once(entry, "ready", "Reel: พร้อมตั้งเวลา (dry-run ผ่าน)",
                     f"{pack.name} -> {day} 20:30. ตั้งจริง: {cmd}  หรือใส่ REEL_AUTO_LIVE=1 ใน .env ให้ตั้งเองครั้งต่อไป", dry)
        return entry

    post = pack / "post.json"
    data = _read(post)
    data["fb_reel_date"] = day.isoformat()
    _write(post, data)
    entry["status"] = "scheduled"
    _notify_once(entry, "scheduled", "Reel: ตั้งเวลาแล้ว",
                 f"{pack.name} -> {day} 20:30. STP ทำเอง: ปักตะกร้า Shopee + ติดป้าย AI ใน Business Suite "
                 f"แล้วรัน fb_post.py manual-done --package {pack}", dry)
    return entry


def load_state(path: Path) -> dict:
    try:
        return _read(path)
    except (OSError, ValueError):
        return {"clips": {}}


def run(folder: Path, root: Path, live: bool, dry: bool) -> dict:
    root = Path(root)
    state_path = root / ".handoff" / "reel_watch.json"
    state = load_state(state_path)
    clips = state.setdefault("clips", {})
    try:
        ready, unstable = list_clips(folder)
    except PermissionError:
        if not dry:
            send("Reel watcher: เปิด folder ไม่ได้", f"{folder} — ให้สิทธิ์ Files and Folders / Full Disk Access แก่ python ที่ launchd ใช้")
        return {"error": "permission"}
    summary = {"seen": len(ready), "unstable": len(unstable), "results": {}}
    for clip in ready:
        key = clip_key(clip)
        entry = clips.setdefault(key, {})
        before = entry.get("status")
        try:
            process(clip, entry, root, live, dry)
        except Exception as e:  # noqa: BLE001 - หนึ่งคลิปพังต้องไม่ล้มทั้งรอบ
            entry["status"] = "error"
            entry["error"] = f"{type(e).__name__}: {e}"[:300]
            _notify_once(entry, "error:" + entry["error"][:40], "Reel watcher: error", f"{clip.name}: {entry['error']}", dry)
        entry["updated"] = datetime.now(TZ).isoformat(timespec="seconds")
        summary["results"][clip.name] = entry.get("status")
        if entry.get("status") != before:
            print(f"{clip.name}: {before} -> {entry.get('status')}")
    if not dry:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        _write(state_path, state)
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=os.environ.get("REEL_VIDEO_DIR") or str(DEFAULT_DIR))
    ap.add_argument("--live", action="store_true", help="ตั้งเวลาบน Facebook จริง (ไม่ใส่ = dry-run ต่อ fb_post เว้นแต่ REEL_AUTO_LIVE=1)")
    ap.add_argument("--dry", action="store_true", help="ไม่เขียนไฟล์/ไม่แจ้งเตือน/ไม่ยิง FB แค่รายงานการจับคู่")
    a = ap.parse_args()
    os.chdir(ROOT)
    (ROOT / "output" / ".handoff").mkdir(parents=True, exist_ok=True)
    lock = open(ROOT / "output" / ".handoff" / "reel_watch.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("reel_watch: รอบก่อนยังรันอยู่ ข้าม")
        return 0
    folder = Path(a.dir).expanduser()
    if not folder.is_dir():
        print(f"reel_watch: ไม่พบ folder {folder} (ข้าม)")
        return 0
    summary = run(folder, Path("output"), live=a.live or auto_live(), dry=a.dry)
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
