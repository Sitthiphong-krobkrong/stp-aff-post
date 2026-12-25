"""
drive_sync — อัปโหลดรูป 4 ใบแบบไม่มีตัวหนังสือ (generated/) ของแต่ละ pack ขึ้น Google Drive ผ่าน rclone
เพื่อให้ STP ทำ Reel ใน Flow จากมือถือได้แม้ Mac ปิด/sleep

Usage:
    python3 scripts/drive_sync.py --package output/ready-to-post/<pack> [...]
    python3 scripts/drive_sync.py --all-pending [--days 7]     # ready-to-post + scheduled ที่ยังไม่ถึงวันโพสต์
    python3 scripts/drive_sync.py --check                      # ทดสอบ rclone + remote
    python3 scripts/drive_sync.py --housekeeping [--dry-run]   # มี clip -> 2-ready, Reel ขึ้น FB แล้ว -> _done
    python3 scripts/drive_sync.py --watch                      # ทุก 15 นาที (launchd): ต่อ final + ย้าย 2-ready เท่านั้น
    python3 scripts/drive_sync.py --migrate [--apply]          # ย้ายโฟลเดอร์แบบเก่า (root) เข้าโครงใหม่; ไม่ใส่ --apply = แค่ list

โครงบน Drive: <DRIVE_FOLDER>/1-todo (รอทำคลิป) | 2-ready (มีคลิปแล้ว รอโพสต์) | _done (โพสต์แล้ว) | _old (เลิกใช้)
ในแต่ละ pack มี flow/ (Start + End) และ meta/ (Start รูปเดียว) ; เจอคลิปแล้วต่อเป็น final.mp4 ข้างคลิป
(Start 2 วิ + คลิป + End 2 วิ) มี final ชุดใดชุดหนึ่ง = พร้อมโพสต์
STP ย้ายโฟลเดอร์เองได้ sync จะตามไปอัปที่ตำแหน่งปัจจุบัน ไม่สร้างซ้ำ

Env (.env git-ignored): DRIVE_REMOTE (default gdrive), DRIVE_FOLDER (default stp-picks-flow)
rclone config อยู่ที่ Mac (~/.config/rclone) ไม่เข้า git. Fail-soft: ล้มแล้วคืน ok=False ไม่ raise ไม่บล็อก pipeline
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.notify import load_env_value, notify
from scripts.pack_layout import gen_dir, image_names

DEFAULT_REMOTE = "gdrive"
DEFAULT_FOLDER = "stp-picks-flow"
FILE_TIMEOUT_S = 300
_PACK_DIRS = ("ready-to-post", "scheduled")
TODO_DIR = "1-todo"    # รอทำคลิป
READY_DIR = "2-ready"  # มีคลิปแล้ว รอโพสต์
DONE_DIR = "_done"     # pack ที่ทำ Reel เสร็จแล้ว ย้ายมาไว้ที่นี่ ไม่ sync ซ้ำ
OLD_DIR = "_old"       # เลิกใช้ ไม่ sync ซ้ำ
_STATUS_DIRS = (OLD_DIR, DONE_DIR, READY_DIR, TODO_DIR)  # เรียงจาก priority สูงไปต่ำ (กรณีชื่อซ้ำหลายที่)
_CLOSED = (DONE_DIR, OLD_DIR)
CLIP_EXTS = (".mp4", ".mov", ".m4v")
TOOL_DIRS = ("flow", "meta")
FINAL_NAME = "final.mp4"  # คลิปที่ต่อหัวท้ายแล้ว (reel_final) = ตัวที่ใช้โพสต์
RECONCILE_BACK_DAYS = 14
LOCK_NAME = "drive_reels.lock"    # กัน watch กับรอบ 19:35 ต่อ/ย้ายพร้อมกัน
STATE_NAME = "drive_watch.json"   # คลิปที่ต่อไม่สำเร็จ: watch ไม่ลองซ้ำจนกว่าชื่อคลิปเปลี่ยน (รอบ 19:35 ลองใหม่)


def dest_base() -> str:
    remote = load_env_value("DRIVE_REMOTE") or DEFAULT_REMOTE
    folder = (load_env_value("DRIVE_FOLDER") or DEFAULT_FOLDER).strip("/")
    return f"{remote.rstrip(':')}:{folder}"


PHONE_TXT = """ขั้นตอนบนมือถือ (Reel / Shopee Video)
1. Flow (ตัวหลัก): เปิด flow/ -> โหมด Start/End frame -> Start = 1-start.png, End = 2-end.png + วาง prompt.txt
   model Veo 3.1 Lite | 9:16 | 8 วินาที | output 1 | Generate 1 ครั้ง
   ดูตัวเลข credit ที่หน้าจอก่อนกด (คาดว่าราว 10 ต่อคลิป)
2. Meta AI (ตัวลอง): เปิด meta/ -> ใส่ 1-start.png รูปเดียว + วาง prompt.txt
   ไม่เอาเสียงพากย์ = ลบบรรทัดสุดท้าย (Voice-over) ; ข้อความเสียงอยู่ใน voice.txt
3. เช็คก่อนใช้: สินค้าไม่เปลี่ยนรูปทรง / มือไม่เพี้ยน / action ทิศถูก / จบที่ผลลัพธ์
4. ไม่ผ่าน = ห้ามกดซ้ำด้วย prompt เดิม
5. ผ่าน = เซฟคลิปลง flow/ หรือ meta/ ตามตัวที่ใช้ gen \n   ภายใน ~15 นาที (ถ้า Mac ตื่นอยู่) ระบบต่อหัวท้ายเป็น final.mp4 (12 วิ) ในโฟลเดอร์เดียวกัน แล้วย้ายไป 2-ready
6. FB Reel: อัป final.mp4 + ใส่เพลง + วาง reel-caption.txt (ลิงก์ -V) + ป้าย AI + ตะกร้า Shopee
7. Shopee Video: อัป final.mp4 + ติดสินค้า + วาง shopee-caption.txt
"""


def ba_files(pack: Path) -> list[tuple[Path, str]]:
    """layout ba-v1: (ไฟล์ต้นทาง, path ปลายทางใน Drive) — เฉพาะที่ Reel ใช้จริง; ไม่ส่ง annotated/"""
    g = gen_dir(pack)
    return [(g / "1-problem.png", "flow/1-start.png"), (g / "4-result.png", "flow/2-end.png"),
            (g / "1-problem.png", "meta/1-start.png"),
            (g / "2-product.png", "extra/2-product.png"), (g / "3-in-use.png", "extra/3-in-use.png")]


def ba_text_files(pack: Path) -> dict[str, str]:
    """flow/ + meta/ (prompt.txt, voice.txt) ของ pack; extra/prompt-4img.txt = แบบ 4 รูป; reel/shopee caption ใช้ไฟล์ของ pack ก่อน; ไม่ raise"""
    out: dict[str, str] = {"PHONE.txt": PHONE_TXT}
    try:
        from scripts import video_prompt
        out.update(video_prompt.build_drive_prompts(pack))
        out["extra/prompt-4img.txt"] = video_prompt.build_ba(pack)[2] + "\n"
    except Exception:  # noqa: BLE001
        pass
    try:
        prod = json.loads((pack / "product.json").read_text(encoding="utf-8"))
        from scripts.reel_watch import _pack_caption, shopee_text
        if (pack / "shopee-caption.txt").exists():
            out["shopee-caption.txt"] = (pack / "shopee-caption.txt").read_text(encoding="utf-8")
        else:
            out["shopee-caption.txt"] = shopee_text(pack, prod)
        if (pack / "reel-caption.txt").exists():
            out["reel-caption.txt"] = (pack / "reel-caption.txt").read_text(encoding="utf-8")
        else:
            out["reel-caption.txt"] = short_reel_caption(_pack_caption(pack), str(prod.get("video_affiliate_link") or ""))
    except Exception:  # noqa: BLE001
        pass
    return out


def text_files(pack: Path) -> dict[str, str]:
    """ไฟล์ข้อความประกอบ: prompt.txt (Flow master prompt) + reel-caption.txt (caption Reels + ลิงก์ -V ถ้ามี); ไม่ raise"""
    from scripts.pack_layout import BA_V1, layout_of
    if layout_of(pack) == BA_V1:
        return ba_text_files(pack)
    out: dict[str, str] = {}
    try:
        from scripts.video_flow import master_prompt
        out["prompt.txt"] = master_prompt() + "\n"
    except Exception:  # noqa: BLE001
        pass
    try:
        prod = json.loads((pack / "product.json").read_text(encoding="utf-8"))
        from scripts.reel_watch import _pack_caption, shopee_text
        out["shopee-caption.txt"] = shopee_text(pack, prod)
        out["reel-caption.txt"] = short_reel_caption(_pack_caption(pack), str(prod.get("video_affiliate_link") or ""))
    except Exception:  # noqa: BLE001
        pass
    return out


def short_reel_caption(caption: str, vlink: str) -> str:
    """FB Reels แบบสั้น (format อยู่ที่ scripts/reel_caption.py): hook + เนื้อหา 1 บรรทัด + hashtag + ลิงก์ -V
    ไม่มีลิงก์ = เตือนด้านบน + เว้น {LINK_V}; ไม่ raise"""
    from scripts.reel_caption import build_reel_caption
    body = build_reel_caption(caption, vlink)
    if body and not vlink:
        return "(ยังไม่มีลิงก์ -V: รัน offer_snippet.py --videos ก่อนโพสต์ Reels)\n\n" + body
    return body


def sync_pack(pack: Path, *, runner=subprocess.run, base: str | None = None, dry_run: bool = False,
              folder: str = TODO_DIR) -> dict:
    """copy รูป generated/ -> <base>/<folder>/<pack.name>/ (folder ว่าง = root แบบเก่า); คืน {pack, ok, uploaded, error}; ไม่ raise"""
    res = {"pack": pack.name, "ok": False, "uploaded": [], "error": ""}
    from scripts.pack_layout import BA_V1, layout_of
    pairs = ba_files(pack) if layout_of(pack) == BA_V1 else [(gen_dir(pack) / n, n) for n in image_names(pack)]
    imgs = [s for s, _d in pairs]
    missing = [i.name for i in imgs if not i.is_file()]
    if missing:
        res["error"] = "missing: " + ",".join(missing)
        return res
    if runner is subprocess.run and not shutil.which("rclone"):
        res["error"] = "rclone_not_installed"
        return res
    base = base or dest_base()
    target = "/".join(x for x in (base, folder, pack.name) if x)
    try:
        for img, dest in pairs:
            argv = ["rclone", "copyto", str(img), f"{target}/{dest}"]
            if dry_run:
                argv.append("--dry-run")
            proc = runner(argv, capture_output=True, text=True, timeout=FILE_TIMEOUT_S)
            if proc.returncode != 0:
                res["error"] = f"{img.name}: {(proc.stderr or '').strip()[-160:]}"
                return res
            res["uploaded"].append(dest)
        with tempfile.TemporaryDirectory() as td:  # ข้อความเป็น best-effort: ล้มไม่ทำให้ pack fail
            for name, body in text_files(pack).items():
                f = Path(td) / Path(name).name
                f.write_text(body, encoding="utf-8")
                argv = ["rclone", "copyto", str(f), f"{target}/{name}"] + (["--dry-run"] if dry_run else [])
                if runner(argv, capture_output=True, text=True, timeout=FILE_TIMEOUT_S).returncode == 0:
                    res["uploaded"].append(name)
    except (subprocess.TimeoutExpired, OSError) as exc:
        res["error"] = type(exc).__name__
        return res
    res["ok"] = True
    return res


def remote_state(*, runner=subprocess.run, base: str | None = None) -> tuple[dict[str, str], dict[str, dict[str, list[str]]]]:
    """อ่าน Drive ครั้งเดียว คืน ({pack: โฟลเดอร์สถานะ ('' = root แบบเก่า)},
    {pack: {'' | 'flow' | 'meta': [ไฟล์วิดีโอ]}} เฉพาะตำแหน่งปัจจุบันของ pack)
    ยังไม่มีโฟลเดอร์บน Drive = ว่าง ; อ่านไม่ได้ = raise (ผู้เรียกต้องไม่อัปต่อ กันสร้างซ้ำ)"""
    base = base or dest_base()
    proc = runner(["rclone", "lsf", "-R", "--max-depth", "4", f"{base}/"], capture_output=True, text=True, timeout=120)
    if proc.returncode == 3:   # rclone exit 3 = directory not found
        return {}, {}
    if proc.returncode != 0:
        raise RuntimeError("อ่าน Drive ไม่ได้: " + (proc.stderr or "").strip()[-160:])
    found: dict[str, set[str]] = {}
    videos: dict[tuple[str, str], dict[str, list[str]]] = {}
    for line in (getattr(proc, "stdout", "") or "").splitlines():
        line = line.strip()
        parts = line.rstrip("/").split("/")
        is_dir = line.endswith("/")
        status = parts[0] if parts[0] in _STATUS_DIRS else ""
        rest = parts[1:] if status else parts
        if not rest or not rest[0]:
            continue
        if len(rest) == 1 and is_dir:
            found.setdefault(rest[0], set()).add(status)
        elif not is_dir and line.lower().endswith(CLIP_EXTS) \
                and (len(rest) == 2 or (len(rest) == 3 and rest[1] in TOOL_DIRS)):   # root ของ pack / flow / meta
            sub = rest[1] if len(rest) == 3 else ""
            videos.setdefault((status, rest[0]), {}).setdefault(sub, []).append(rest[-1])
    where = {name: next((d for d in (*_STATUS_DIRS, "") if d in dirs), "") for name, dirs in found.items()}
    return where, {name: videos[(d, name)] for name, d in where.items() if (d, name) in videos}


@contextlib.contextmanager
def _reel_lock(root: Path = Path("output"), *, wait: bool = True):
    """yield True เมื่อได้ lock ; wait=False แล้วมีคนถืออยู่ = yield False"""
    path = root / ".handoff" / LOCK_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as fh:   # ปิดไฟล์ = ปล่อย lock
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except BlockingIOError:
            yield False
            return
        yield True


def _load_bad(root: Path) -> set[str]:
    try:
        return set(json.loads((root / ".handoff" / STATE_NAME).read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        return set()


def _save_bad(root: Path, keys: set[str]) -> None:
    path = root / ".handoff" / STATE_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sorted(keys), ensure_ascii=False), encoding="utf-8")


def _stitch_remote(remote_pack: str, sub: str, clips: list[str], *, runner, stitch_fn) -> tuple[str, bool]:
    """โหลดคลิป (+ รูป Start/End จาก flow/ เมื่อมีคลิปเดียว) -> ต่อ -> อัป final.mp4 ข้างคลิป
    หลายคลิป (clips = ช็อตที่ pick_shots เลือกแล้ว) = ต่อตามลำดับช็อต ไม่ใช้รูปนิ่ง ตัดรอบเสียงพูดเอง
    ถ้ามี edit.txt ในโฟลเดอร์ (ไม่บังคับ) ใช้ trim/opacity ที่ระบุทับ
    คืน (error, คลิปมีปัญหาเอง) ; error ว่าง = สำเร็จ ; โหลด/อัปพลาด = ชั่วคราว ลองใหม่ได้"""
    # import ตอนใช้: reel_edit ต้องมี numpy ซึ่ง python ของ launchd job อื่น (check-ready) ไม่มี
    from scripts.reel_edit import parse_overrides as _parse_overrides
    folder = f"{remote_pack}/{sub}" if sub else remote_pack
    multi = len(clips) > 1
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        start, end, out = t / "start.png", t / "end.png", t / FINAL_NAME
        srcs = [t / f"clip{i}{Path(c).suffix}" for i, c in enumerate(clips)]
        wanted = [(f"{folder}/{c}", s) for c, s in zip(clips, srcs)]
        if not multi:
            wanted = [(f"{remote_pack}/flow/1-start.png", start), (f"{remote_pack}/flow/2-end.png", end), *wanted]
        for remote, local in wanted:
            proc = runner(["rclone", "copyto", remote, str(local)], capture_output=True, text=True, timeout=FILE_TIMEOUT_S)
            if proc.returncode != 0:
                return f"โหลด {remote.rsplit('/', 1)[-1]} ไม่ได้: " + (proc.stderr or "").strip()[-120:], False
        trims: list[str | None] = []
        opacity = None
        if multi:
            ov = t / "edit.txt"
            if runner(["rclone", "copyto", f"{folder}/edit.txt", str(ov)], capture_output=True, text=True,
                      timeout=FILE_TIMEOUT_S).returncode == 0 and ov.exists():
                try:
                    by_name, opacity = _parse_overrides(ov.read_text(encoding="utf-8"))
                except (ValueError, OSError) as exc:
                    return str(exc)[:200], True
                trims = [by_name.get(c) for c in clips]
        try:
            if multi:
                stitch_fn(start, srcs[0], end, out, runner=runner, shots=srcs, trims=trims, opacity=opacity)
            else:
                stitch_fn(start, srcs[0], end, out, runner=runner)
        except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
            return str(exc)[:200], True
        # --ignore-existing: ถ้ามีคนวาง final.mp4 ระหว่างที่ต่ออยู่ ห้ามเขียนทับ (ไฟล์สินค้าต้อง archive ก่อนแทนที่)
        proc = runner(["rclone", "copyto", str(out), f"{folder}/{FINAL_NAME}", "--ignore-existing"],
                      capture_output=True, text=True, timeout=FILE_TIMEOUT_S)
        if proc.returncode == 0:
            return "", False
        return "อัป final.mp4 ไม่ได้: " + (proc.stderr or "").strip()[-120:], False


def build_finals(*, runner=subprocess.run, base: str | None = None, dry_run: bool = False, stitch_fn=None,
                 skip: frozenset[str] | set[str] = frozenset()) -> dict:
    """คลิปใน 1-todo / 2-ready ที่ยังไม่มี final.mp4 -> ต่อให้ ; ไม่แก้คลิปต้นฉบับ ; ไม่ raise (ยกเว้นอ่าน Drive ไม่ได้)"""
    if stitch_fn is None:
        from scripts.reel_final import stitch as stitch_fn
    out: dict = {"built": [], "failed": {}, "bad": []}
    base = base or dest_base()
    where, videos = out["state"] = remote_state(runner=runner, base=base)
    from scripts.reel_edit import pick_shots as _pick_shots
    for name in sorted(videos):
        if where[name] not in (TODO_DIR, READY_DIR):
            continue
        for sub, files in sorted(videos[name].items()):
            clips = sorted(f for f in files if f.lower() != FINAL_NAME)
            if not clips or len(clips) != len(files):   # ไม่มีคลิป หรือมี final แล้ว
                continue
            clips = _pick_shots(clips) or clips[-1:]   # ช็อต shotN เรียงตามลำดับ ; ไม่ใช่ = คลิปล่าสุดตัวเดียวเหมือนเดิม
            label = f"{name}/{sub}" if sub else name
            key = f"{name}/{sub}/{'|'.join(clips)}"
            if key in skip:
                continue
            if dry_run:
                out["built"].append(label)
                continue
            err, bad_clip = _stitch_remote(f"{base}/{where[name]}/{name}", sub, clips,
                                           runner=runner, stitch_fn=stitch_fn)
            if not err:
                out["built"].append(label)
                continue
            if bad_clip or where[name] == READY_DIR:
                out["bad"].append(key)
            if where[name] == TODO_DIR:   # 2-ready ที่ STP ย้ายเอง/pack เก่า ไม่ต้องเตือน
                out["failed"][label] = err
    return out


def _move(name: str, src: str, dst: str, *, runner, base: str, dry_run: bool) -> str:
    """rclone moveto <base>/<src>/<name> -> <base>/<dst>/<name>; คืน error ('' = สำเร็จ)"""
    a = "/".join(x for x in (base, src, name) if x)
    argv = ["rclone", "moveto", a, f"{base}/{dst}/{name}"] + (["--dry-run"] if dry_run else [])
    proc = runner(argv, capture_output=True, text=True, timeout=FILE_TIMEOUT_S)
    return "" if proc.returncode == 0 else ((proc.stderr or "").strip()[-160:] or f"exit {proc.returncode}")


def mark_done(pack_name: str, *, runner=subprocess.run, base: str | None = None, dry_run: bool = False) -> dict:
    """ย้ายโฟลเดอร์ pack (จาก 1-todo / 2-ready / root) -> _done; ไม่ raise; ไม่มีบน Drive หรือปิดแล้ว = ok (skipped)"""
    res = {"pack": pack_name, "ok": False, "moved": False, "error": ""}
    if runner is subprocess.run and not shutil.which("rclone"):
        res["error"] = "rclone_not_installed"
        return res
    base = base or dest_base()
    try:
        src = remote_state(runner=runner, base=base)[0].get(pack_name)
        if src is None or src in _CLOSED:
            res["ok"] = True   # ไม่เคยขึ้น Drive หรือย้ายไปแล้ว
            return res
        res["error"] = _move(pack_name, src, DONE_DIR, runner=runner, base=base, dry_run=dry_run)
        if res["error"]:
            return res
    except (subprocess.TimeoutExpired, OSError, RuntimeError) as exc:
        res["error"] = str(exc)[:160] or type(exc).__name__
        return res
    res["ok"] = res["moved"] = True
    return res


def promote_ready(*, runner=subprocess.run, base: str | None = None, dry_run: bool = False, stitch_fn=None,
                  skip: frozenset[str] | set[str] = frozenset()) -> dict:
    """ต่อ final.mp4 ก่อน แล้วย้ายโฟลเดอร์ใน 1-todo ที่มี final -> 2-ready ; ต่อไม่สำเร็จ = อยู่ 1-todo ; ไม่ raise"""
    out: dict = {"moved": [], "built": [], "failed": {}, "bad": [], "error": ""}
    base = base or dest_base()
    try:
        built = build_finals(runner=runner, base=base, dry_run=dry_run, stitch_fn=stitch_fn, skip=skip)
        out["built"], out["failed"], out["bad"] = built["built"], built["failed"], built["bad"]
        # สร้าง final ใหม่จริงถึงอ่าน Drive ซ้ำ (รอบที่ไม่มีอะไรใหม่ = อ่านครั้งเดียว)
        where, videos = remote_state(runner=runner, base=base) if built["built"] and not dry_run else built["state"]
        ready = {n for n, subs in videos.items() if any(f.lower() == FINAL_NAME for fs in subs.values() for f in fs)}
        if dry_run:   # final ยังไม่ถูกสร้างจริง: นับตัวที่จะต่อด้วย
            ready |= {label.split("/")[0] for label in out["built"]}
        for name in sorted(n for n in ready if where[n] == TODO_DIR):
            err = _move(name, TODO_DIR, READY_DIR, runner=runner, base=base, dry_run=dry_run)
            if err:
                out["failed"][name] = err
            else:
                out["moved"].append(name)
    except (subprocess.TimeoutExpired, OSError, RuntimeError) as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"[:200]
    return out


def watch(root: Path = Path("output"), *, runner=subprocess.run, base: str | None = None, stitch_fn=None,
          notify_fn=notify) -> dict:
    """รอบทุก 15 นาที: ต่อคลิปใหม่ + ย้าย 2-ready ; ไม่เรียก FB ไม่อัปรูป ; มีรอบอื่นทำอยู่ = ข้าม ; ไม่ raise"""
    out: dict = {"moved": [], "built": [], "failed": {}, "error": "", "skipped": ""}
    if runner is subprocess.run and not shutil.which("rclone"):
        out["error"] = "rclone_not_installed"
        return out
    try:
        with _reel_lock(root, wait=False) as got:
            if not got:
                out["skipped"] = "busy"
                return out
            known = _load_bad(root)
            res = promote_ready(runner=runner, base=base, stitch_fn=stitch_fn, skip=known)
            out.update({k: res[k] for k in ("moved", "built", "failed", "error")})
            if res["bad"]:
                _save_bad(root, known | set(res["bad"]))
            new_bad = [k for k in res["bad"] if k.rsplit("/", 1)[0].rstrip("/") in res["failed"]]
            if new_bad:
                notify_fn("STP Picks: ต่อคลิปไม่สำเร็จ (ยังอยู่ 1-todo)",
                          "; ".join(f"{k}: {v}" for k, v in res["failed"].items())[:300], tags="warning")
    except Exception as exc:  # noqa: BLE001 - background job
        out["error"] = f"{type(exc).__name__}: {exc}"[:200]
    return out


def migrate_plan(where: dict[str, str], clips: set[str], today: date | None = None) -> list[tuple[str, str]]:
    """โฟลเดอร์แบบเก่าที่อยู่ root -> ปลายทาง: มีคลิป = 2-ready, วันโพสต์ยังไม่ถึง = 1-todo, เลยแล้ว/อ่านวันไม่ได้ = _old"""
    lo = (today or date.today()).isoformat()
    plan = []
    for name in sorted(n for n, d in where.items() if d == ""):
        day = name[:10]
        upcoming = day[:4].isdigit() and day >= lo
        plan.append((name, READY_DIR if name in clips else TODO_DIR if upcoming else OLD_DIR))
    return plan


def migrate(*, runner=subprocess.run, base: str | None = None, apply: bool = False, today: date | None = None) -> dict:
    """default แค่ list (ไม่แตะ Drive); apply=True ถึงย้ายจริง; ไม่ raise"""
    out: dict = {"apply": apply, "plan": {}, "failed": {}, "error": ""}
    base = base or dest_base()
    try:
        where, clips = remote_state(runner=runner, base=base)
        for name, dst in migrate_plan(where, clips, today):
            out["plan"][name] = dst
            if apply:
                err = _move(name, "", dst, runner=runner, base=base, dry_run=False)
                if err:
                    out["failed"][name] = err
    except (subprocess.TimeoutExpired, OSError, RuntimeError) as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"[:200]
    return out


def _hook(text: str) -> str:
    """บรรทัดแรกของ caption (hook) normalize แล้ว ใช้จับคู่ pack กับโพสต์บน FB"""
    first = next((l for l in (text or "").splitlines() if l.strip()), "")
    return "".join(ch for ch in first.lower() if ch.isalnum())


def fb_reel_hooks() -> set[str]:
    """hook ของ Reels ที่อยู่บน Page แล้ว (เผยแพร่แล้ว + ตั้งเวลาไว้) จาก Graph API แบบ read-only; ล้มเหลว = raise"""
    import requests

    from scripts.fb_post import GRAPH, load_env, resolve_page_token
    env = load_env()
    page, ver = env["FB_PAGE_ID"], env.get("FB_GRAPH_VERSION", "v21.0")
    sess = requests.Session()
    token = resolve_page_token(sess, env["FB_PAGE_TOKEN"], page, ver)
    hooks: set[str] = set()

    def fetch(path: str, fields: str) -> list[dict]:
        r = sess.get(f"{GRAPH}/{ver}/{page}/{path}", params={"fields": fields, "limit": 100, "access_token": token},
                     timeout=30).json()
        if "error" in r or "data" not in r:
            raise RuntimeError(f"อ่าน {path} ไม่ได้: " + json.dumps(r.get("error", r), ensure_ascii=False)[:160].replace(token, "***"))
        return r["data"]

    for v in fetch("video_reels", "description"):
        hooks.add(_hook(v.get("description", "")))
    for p in fetch("scheduled_posts", "message,attachments{type}"):
        types = [a.get("type") for a in (p.get("attachments") or {}).get("data", [])]
        if "video_inline" in types:
            hooks.add(_hook(p.get("message", "")))
    hooks.discard("")
    return hooks


def pack_hooks(pack: Path) -> set[str]:
    """hook จาก caption.txt และ reel-caption.txt (บรรทัดแรกของสองไฟล์อาจต่างกัน)"""
    hooks = {_hook((pack / n).read_text(encoding="utf-8")) for n in ("caption.txt", "reel-caption.txt") if (pack / n).is_file()}
    hooks.discard("")
    return hooks


def reconcile_done(packs: list[Path], *, hooks: set[str] | None = None, dry_run: bool = False) -> dict:
    """pack ที่มี Reel บน FB แล้ว (ตรง hook) -> ย้ายโฟลเดอร์บน Drive ไป _done/; ไม่ raise"""
    out = {"moved": [], "failed": {}, "error": ""}
    if not packs:
        return out
    try:
        hooks = fb_reel_hooks() if hooks is None else hooks
    except Exception as exc:  # noqa: BLE001 - fail-soft
        out["error"] = f"{type(exc).__name__}: {exc}"[:200]
        return out
    for pk in packs:
        if pack_hooks(pk) & hooks:
            r = mark_done(pk.name, dry_run=dry_run)
            if r["moved"]:
                out["moved"].append(pk.name)
            elif not r["ok"]:
                out["failed"][pk.name] = r["error"]
    return out


def pending_packs(root: Path = Path("output"), days: int = 7, today: date | None = None, *,
                  back: int = 0, subs: tuple[str, ...] = _PACK_DIRS) -> list[Path]:
    """pack ใน subs ที่ target_post_date อยู่ในช่วง today-back..today+days"""
    now = today or date.today()
    lo, hi = now - timedelta(days=back), now + timedelta(days=days)
    out = []
    for sub in subs:
        for pj in sorted((root / sub).glob("*/product.json")):
            try:
                td = json.loads(pj.read_text(encoding="utf-8")).get("target_post_date")
                if td and lo <= date.fromisoformat(td) <= hi:
                    out.append(pj.parent)
            except (OSError, ValueError):
                continue
    return out


def recent_packs(root: Path = Path("output"), days: int = 7, today: date | None = None) -> list[Path]:
    """สำหรับ reconcile: ย้อนหลัง 14 วัน รวม published/ (mark-published ย้าย pack ไปแล้วหลังเลยเวลาโพสต์)"""
    return pending_packs(root, days, today, back=RECONCILE_BACK_DAYS, subs=(*_PACK_DIRS, "published"))


def wants_reel(pack: Path) -> bool:
    """pack ที่เลือกทำ Reel: video-pick / มีคลิปแล้ว / มีลิงก์ -V"""
    try:
        p = json.loads((pack / "product.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return any(p.get(k) for k in ("video_recommended", "reel_planned", "video_affiliate_link", "video_sub_id"))


def sync_packs(packs: list[Path], *, notify_fn=notify, runner=subprocess.run, dry_run: bool = False,
               only_reel: bool = True) -> dict:
    """sync หลาย pack + ntfy 1 ครั้ง; ไม่ raise (เรียกจาก background job ได้เลย)
    only_reel=True ข้าม pack ที่ไม่ได้เลือกทำ Reel (รายงานใน skipped)"""
    summary: dict = {"ok": [], "failed": {}, "skipped": []}
    try:
        if only_reel:
            summary["skipped"] = [p.name for p in packs if not wants_reel(p)]
            packs = [p for p in packs if p.name not in summary["skipped"]]
        where = remote_state(runner=runner)[0] if packs and not dry_run else {}
        for p in packs:
            folder = where.get(p.name, TODO_DIR)
            if folder in _CLOSED:
                continue
            r = sync_pack(p, runner=runner, dry_run=dry_run, folder=folder)
            if r["ok"]:
                summary["ok"].append(r["pack"])
            else:
                summary["failed"][r["pack"]] = r["error"]
        if packs and not dry_run:
            if summary["ok"]:
                notify_fn("STP Picks: รูปขึ้น Drive แล้ว",
                          f"{len(summary['ok'])} pack พร้อมทำ Reel จากมือถือ: " + ", ".join(summary["ok"])[:200],
                          tags="cloud")
            if summary["failed"]:
                notify_fn("STP Picks: อัปโหลด Drive ไม่สำเร็จ",
                          "; ".join(f"{k}: {v}" for k, v in summary["failed"].items())[:300], tags="warning")
    except Exception as exc:  # noqa: BLE001 - fail-soft
        summary["error"] = f"{type(exc).__name__}: {exc}"[:200]
    return summary


def housekeeping(root: Path = Path("output"), *, runner=subprocess.run, dry_run: bool = False,
                 today: date | None = None, notify_fn=notify) -> dict:
    """งานประจำรอบ 19:35: มีคลิป -> 2-ready, Reel ขึ้น FB แล้ว -> _done,
    และอัป pack ที่ตั้งเวลาแล้วแต่เพิ่งถูกเลือกทำ Reel (ยังไม่มีบน Drive); ไม่ raise"""
    out: dict = {"ready": [], "final": [], "stitch_failed": {}, "done": [], "uploaded": [], "error": ""}
    if runner is subprocess.run and not shutil.which("rclone"):
        out["error"] = "rclone_not_installed"
        return out
    try:
        with _reel_lock(root):   # รอให้ watch ที่ทำอยู่จบก่อน
            _housekeep(out, root, runner=runner, dry_run=dry_run, today=today, notify_fn=notify_fn)
    except Exception as exc:  # noqa: BLE001 - fail-soft
        out["error"] = f"{type(exc).__name__}: {exc}"[:200]
    return out


def _housekeep(out: dict, root: Path, *, runner, dry_run: bool, today: date | None, notify_fn) -> None:
    base = dest_base()
    promoted = promote_ready(runner=runner, base=base, dry_run=dry_run)
    if not (dry_run or promoted["error"]):
        _save_bad(root, set(promoted["bad"]))   # ลองใหม่ทุกคลิปแล้ว: จำเฉพาะที่ยังเสีย
    out["ready"], out["error"] = promoted["moved"], promoted["error"]
    out["final"], out["stitch_failed"] = promoted["built"], promoted["failed"]
    if out["stitch_failed"] and not dry_run:
        notify_fn("STP Picks: ต่อคลิปไม่สำเร็จ (ยังอยู่ 1-todo)",
                  "; ".join(f"{k}: {v}" for k, v in out["stitch_failed"].items())[:300], tags="warning")
    if out["error"]:
        return
    where = remote_state(runner=runner, base=base)[0]
    open_packs = [p for p in recent_packs(root, today=today) if where.get(p.name, DONE_DIR) not in _CLOSED]
    rec = reconcile_done(open_packs, dry_run=dry_run)
    out["done"], out["error"] = rec["moved"], rec["error"]
    missing = [p for p in pending_packs(root, today=today, subs=("scheduled",))
               if p.name not in where and wants_reel(p)]
    if missing:
        out["uploaded"] = sync_packs(missing, notify_fn=notify_fn, runner=runner, dry_run=dry_run)["ok"]


def check(runner=subprocess.run) -> tuple[bool, str]:
    if runner is subprocess.run and not shutil.which("rclone"):
        return False, "ไม่พบ rclone (brew install rclone)"
    base = dest_base()
    try:
        proc = runner(["rclone", "lsd", base.split(":")[0] + ":"], capture_output=True, text=True, timeout=60)
    except (subprocess.TimeoutExpired, OSError) as exc:
        return False, type(exc).__name__
    return proc.returncode == 0, (f"OK -> {base}" if proc.returncode == 0 else (proc.stderr or "").strip()[-200:])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--package", nargs="+", type=Path)
    ap.add_argument("--all-pending", action="store_true")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--reconcile", action="store_true", help="เช็ค Reels บน FB (Graph API) แล้วย้าย pack ที่มี Reel แล้วไป _done/")
    ap.add_argument("--mark-done", nargs="+", metavar="PACK_NAME", help="ย้าย pack บน Drive ไป _done/")
    ap.add_argument("--housekeeping", action="store_true", help="มีคลิป -> 2-ready, Reel ขึ้น FB แล้ว -> _done")
    ap.add_argument("--watch", action="store_true", help="ต่อคลิปใหม่ + ย้าย 2-ready (launchd ทุก 15 นาที)")
    ap.add_argument("--migrate", action="store_true", help="list โฟลเดอร์แบบเก่าที่จะย้าย (ใส่ --apply ถึงย้ายจริง)")
    ap.add_argument("--apply", action="store_true", help="ใช้กับ --migrate")
    a = ap.parse_args(argv)
    if a.check:
        ok, msg = check()
        print(msg)
        return 0 if ok else 1
    if a.watch:
        res = watch()
        if any(res.values()):   # ไม่มีอะไรใหม่ = ไม่เขียน log
            print(json.dumps(res, ensure_ascii=False))
        return 1 if res["error"] else 0
    if a.migrate:
        res = migrate(apply=a.apply and not a.dry_run)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 1 if res["error"] or res["failed"] else 0
    if a.housekeeping:
        res = housekeeping(dry_run=a.dry_run)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 1 if res["error"] else 0
    if a.mark_done:
        rs = [mark_done(n, dry_run=a.dry_run) for n in a.mark_done]
        print(json.dumps(rs, ensure_ascii=False, indent=2))
        return 0 if all(r["ok"] for r in rs) else 1
    if a.reconcile:
        rec = reconcile_done(recent_packs(days=a.days), dry_run=a.dry_run)
        print(json.dumps(rec, ensure_ascii=False, indent=2))
        return 1 if rec["error"] or rec["failed"] else 0
    packs = list(a.package or []) + (pending_packs(days=a.days) if a.all_pending else [])
    if not packs:
        print("ระบุ --package <dir> หรือ --all-pending")
        return 2
    if a.all_pending and not a.dry_run:
        with _reel_lock():
            promote_ready()
        reconcile_done(recent_packs(days=a.days))   # Reel อยู่บน FB แล้ว -> _done ก่อน sync (fail-soft)
    s = sync_packs(packs, dry_run=a.dry_run, only_reel=not a.package)  # --package = สั่งเอง ไม่กรอง
    print(json.dumps(s, ensure_ascii=False, indent=2))
    return 1 if s["failed"] or s.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(main())
