"""
drive_sync — อัปโหลดรูป 4 ใบแบบไม่มีตัวหนังสือ (generated/) ของแต่ละ pack ขึ้น Google Drive ผ่าน rclone
เพื่อให้ STP ทำ Reel ใน Flow จากมือถือได้แม้ Mac ปิด/sleep

Usage:
    python3 scripts/drive_sync.py --package output/ready-to-post/<pack> [...]
    python3 scripts/drive_sync.py --all-pending [--days 7]     # ready-to-post + scheduled ที่ยังไม่ถึงวันโพสต์
    python3 scripts/drive_sync.py --check                      # ทดสอบ rclone + remote

Env (.env git-ignored): DRIVE_REMOTE (default gdrive), DRIVE_FOLDER (default stp-picks-flow)
rclone config อยู่ที่ Mac (~/.config/rclone) ไม่เข้า git. Fail-soft: ล้มแล้วคืน ok=False ไม่ raise ไม่บล็อก pipeline
"""
from __future__ import annotations

import argparse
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
DONE_DIR = "_done"   # pack ที่ทำ Reel เสร็จแล้ว ย้ายมาไว้ที่นี่ ไม่ sync ซ้ำ


def dest_base() -> str:
    remote = load_env_value("DRIVE_REMOTE") or DEFAULT_REMOTE
    folder = (load_env_value("DRIVE_FOLDER") or DEFAULT_FOLDER).strip("/")
    return f"{remote.rstrip(':')}:{folder}"


PHONE_TXT = """ขั้นตอนบนมือถือ (Reel / Shopee Video)
1. Flow: เลือกโหมด Start/End frame -> Start = 1-start-problem.png, End = 2-end-result.png (ไม่มีโหมดนี้ใช้ extra/ + prompt-4img.txt)
2. วาง prompt.txt | ค่า Flow ตายตัว: 9:16 | 10 วินาที | 720p | output 1 | ~30 credits | Generate 1 ครั้งเท่านั้น
3. เช็ค 3 จุดก่อนโหลด: เฟรมแรก = ปัญหา / ทิศ action ถูกตลอดคลิป / เฟรมท้าย = ผลลัพธ์
4. ไม่ผ่าน = ห้ามกดซ้ำด้วย prompt เดิม (retry 1 ครั้งด้วย account ที่ 2 โดยแก้ prompt/โหมด) แล้วแจ้ง
5. ผ่าน = เซฟเป็น clip.mp4 ในโฟลเดอร์นี้
6. FB Reel: อัป + ใส่เพลง + วาง reel-caption.txt (ลิงก์ -V) + ป้าย AI + ตะกร้า Shopee
7. Shopee Video: อัป + ติดสินค้า + วาง shopee-caption.txt
"""


def ba_files(pack: Path) -> list[tuple[Path, str]]:
    """layout ba-v1: (ไฟล์ต้นทาง, path ปลายทางใน Drive) — เฉพาะที่ Reel ใช้จริง; ไม่ส่ง annotated/"""
    g = gen_dir(pack)
    return [(g / "1-problem.png", "1-start-problem.png"), (g / "4-result.png", "2-end-result.png"),
            (g / "2-product.png", "extra/2-product.png"), (g / "3-in-use.png", "extra/3-in-use.png")]


def ba_text_files(pack: Path) -> dict[str, str]:
    """prompt.txt = prompt A (Start/End) ของ pack; prompt-4img.txt = แบบ B; reel/shopee caption ใช้ไฟล์ของ pack ก่อน; ไม่ raise"""
    out: dict[str, str] = {"PHONE.txt": PHONE_TXT}
    try:
        from scripts import video_prompt
        _md, a, b = video_prompt.build_ba(pack)
        out["prompt.txt"], out["extra/prompt-4img.txt"] = a + "\n", b + "\n"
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
    """FB Reels แบบสั้น: hook + จุดเด่น 1 บรรทัด + hashtag <=3 + ลิงก์ -V (ไม่มีลิงก์ = เตือนด้านบน); ไม่ raise"""
    lines = [l.strip() for l in caption.splitlines() if l.strip()]
    if not lines:
        return ""
    hook = lines[0]
    tags = next((l for l in reversed(lines) if l.startswith("#")), "#STPPicks")
    tags = " ".join([t for t in tags.split() if t.lower() != "#shopeeaffiliate"][:3]) or "#STPPicks"
    detail = next((l for l in lines[1:] if not l.startswith("#") and "http" not in l and not l.startswith("พิกัด")), "")
    body = "\n\n".join(x for x in (hook, detail.lstrip("• "), tags) if x)
    if not vlink:
        return "(ยังไม่มีลิงก์ -V: รัน offer_snippet.py --videos ก่อนโพสต์ Reels)\n\n" + body + "\n"
    return f"{body}\nพิกัดสินค้า: {vlink}\n"


def sync_pack(pack: Path, *, runner=subprocess.run, base: str | None = None, dry_run: bool = False) -> dict:
    """copy 4 รูป generated/ -> <base>/<pack.name>/; คืน {pack, ok, uploaded, error}; ไม่ raise"""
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
    try:
        for img, dest in pairs:
            argv = ["rclone", "copyto", str(img), f"{base}/{pack.name}/{dest}"]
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
                argv = ["rclone", "copyto", str(f), f"{base}/{pack.name}/{name}"] + (["--dry-run"] if dry_run else [])
                if runner(argv, capture_output=True, text=True, timeout=FILE_TIMEOUT_S).returncode == 0:
                    res["uploaded"].append(name)
    except (subprocess.TimeoutExpired, OSError) as exc:
        res["error"] = type(exc).__name__
        return res
    res["ok"] = True
    return res


def done_packs(*, runner=subprocess.run, base: str | None = None) -> set[str]:
    """ชื่อ pack ที่อยู่ใน <base>/_done/ แล้ว; ล้มเหลว = set ว่าง (fail-soft)"""
    base = base or dest_base()
    try:
        proc = runner(["rclone", "lsf", "--dirs-only", f"{base}/{DONE_DIR}/"], capture_output=True, text=True, timeout=60)
    except (subprocess.TimeoutExpired, OSError):
        return set()
    if proc.returncode != 0:
        return set()
    return {l.strip().rstrip("/") for l in (getattr(proc, "stdout", "") or "").splitlines() if l.strip()}


def mark_done(pack_name: str, *, runner=subprocess.run, base: str | None = None, dry_run: bool = False) -> dict:
    """ย้าย <base>/<pack> -> <base>/_done/<pack> (rclone moveto); ไม่ raise; ไม่มี folder บน Drive = ok (skipped)"""
    res = {"pack": pack_name, "ok": False, "moved": False, "error": ""}
    if runner is subprocess.run and not shutil.which("rclone"):
        res["error"] = "rclone_not_installed"
        return res
    base = base or dest_base()
    try:
        ls = runner(["rclone", "lsf", "--dirs-only", f"{base}/"], capture_output=True, text=True, timeout=60)
        if ls.returncode != 0:
            res["error"] = (ls.stderr or "").strip()[-160:]
            return res
        if pack_name not in {l.strip().rstrip("/") for l in (ls.stdout or "").splitlines()}:
            res["ok"] = True   # ไม่เคยขึ้น Drive หรือย้ายไปแล้ว
            return res
        argv = ["rclone", "moveto", f"{base}/{pack_name}", f"{base}/{DONE_DIR}/{pack_name}"] + (["--dry-run"] if dry_run else [])
        proc = runner(argv, capture_output=True, text=True, timeout=FILE_TIMEOUT_S)
        if proc.returncode != 0:
            res["error"] = (proc.stderr or "").strip()[-160:]
            return res
    except (subprocess.TimeoutExpired, OSError) as exc:
        res["error"] = type(exc).__name__
        return res
    res["ok"] = res["moved"] = True
    return res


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


def pack_hook(pack: Path) -> str:
    for name in ("caption.txt",):
        f = pack / name
        if f.is_file():
            return _hook(f.read_text(encoding="utf-8"))
    return ""


def reconcile_done(packs: list[Path], *, hooks: set[str] | None = None, dry_run: bool = False) -> dict:
    """pack ที่มี Reel บน FB แล้ว (ตรง hook) -> ย้ายโฟลเดอร์บน Drive ไป _done/; ไม่ raise"""
    out = {"moved": [], "failed": {}, "error": ""}
    try:
        hooks = fb_reel_hooks() if hooks is None else hooks
    except Exception as exc:  # noqa: BLE001 - fail-soft
        out["error"] = f"{type(exc).__name__}: {exc}"[:200]
        return out
    for pk in packs:
        h = pack_hook(pk)
        if h and h in hooks:
            r = mark_done(pk.name, dry_run=dry_run)
            if r["moved"]:
                out["moved"].append(pk.name)
            elif not r["ok"]:
                out["failed"][pk.name] = r["error"]
    return out


def pending_packs(root: Path = Path("output"), days: int = 7, today: date | None = None) -> list[Path]:
    """pack ใน ready-to-post/scheduled ที่ target_post_date อยู่ในช่วง today..today+days"""
    lo = today or date.today()
    hi = lo + timedelta(days=days)
    out = []
    for sub in _PACK_DIRS:
        for pj in sorted((root / sub).glob("*/product.json")):
            try:
                td = json.loads(pj.read_text(encoding="utf-8")).get("target_post_date")
                if td and lo <= date.fromisoformat(td) <= hi:
                    out.append(pj.parent)
            except (OSError, ValueError):
                continue
    return out


def sync_packs(packs: list[Path], *, notify_fn=notify, runner=subprocess.run, dry_run: bool = False) -> dict:
    """sync หลาย pack + ntfy 1 ครั้ง; ไม่ raise (เรียกจาก background job ได้เลย)"""
    summary = {"ok": [], "failed": {}}
    try:
        done = set() if dry_run else done_packs(runner=runner)
        for p in packs:
            if p.name in done:
                continue
            r = sync_pack(p, runner=runner, dry_run=dry_run)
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
    a = ap.parse_args(argv)
    if a.check:
        ok, msg = check()
        print(msg)
        return 0 if ok else 1
    if a.mark_done:
        rs = [mark_done(n, dry_run=a.dry_run) for n in a.mark_done]
        print(json.dumps(rs, ensure_ascii=False, indent=2))
        return 0 if all(r["ok"] for r in rs) else 1
    if a.reconcile:
        rec = reconcile_done(pending_packs(days=a.days), dry_run=a.dry_run)
        print(json.dumps(rec, ensure_ascii=False, indent=2))
        return 1 if rec["error"] or rec["failed"] else 0
    packs = list(a.package or []) + (pending_packs(days=a.days) if a.all_pending else [])
    if not packs:
        print("ระบุ --package <dir> หรือ --all-pending")
        return 2
    if a.all_pending and not a.dry_run:
        reconcile_done(packs)   # Reel อยู่บน FB แล้ว -> _done ก่อน sync (fail-soft)
    s = sync_packs(packs, dry_run=a.dry_run)
    print(json.dumps(s, ensure_ascii=False, indent=2))
    return 1 if s["failed"] or s.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(main())
