"""
schedule_batch — คำสั่งเดียวหลัง STP OK รูป: ตั้งเวลา FB + ติดป้าย AI + verify ทุก pack

    python3 scripts/pipeline.py schedule-batch <pack...>          # dry-run (default): ไม่ใช้ network ไม่เขียน post.json
    python3 scripts/pipeline.py schedule-batch <pack...> --live   # ยิงจริง (ต้องได้ OK จาก STP)

- การสร้างโพสต์/ติดป้ายใช้ fb_post.main ตัวเดิม (guard กันซ้ำ, 2 โพสต์/วัน, กู้ fb_pending อยู่ที่นั่น)
- รันซ้ำได้: pack ที่มี fb id แล้วไม่สร้างใหม่ ติดเฉพาะป้าย AI ที่ค้าง แล้ว verify อีกรอบ
- verify อ่าน scheduled_posts: id, เวลา, caption, จำนวนรูป; ป้าย AI อ่านค่ากลับผ่าน API ไม่ได้
- stdout ไม่เกิน MAX_LINES บรรทัด; รายละเอียดลง output/logs/schedule_batch-<เวลา>.log (ไม่มี token)
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import io
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import fb_post, release_gate
from scripts.pack_layout import image_names

MAX_LINES = 15
SCHEDULED_DIR = Path("output/scheduled")
LOG_DIR = Path("output/logs")


def _find(pack: Path) -> Path:
    """pack ที่ mark-scheduled ย้ายไป scheduled/ แล้ว ยังรันคำสั่งเดิมซ้ำได้"""
    moved = SCHEDULED_DIR / pack.name
    return moved if not pack.is_dir() and moved.is_dir() else pack


def preflight(pack: Path, accept_stale: bool = False) -> str:
    """ตรวจแบบ offline; คืน '' = พร้อมตั้งเวลา"""
    if not pack.is_dir():
        return "ไม่พบ pack"
    lost = [n for n in image_names(pack) if not (pack / "annotated" / n).is_file()]
    if lost:
        return f"ไม่มี annotated {', '.join(lost)}"
    errors = fb_post.check_posting_rules(pack) + release_gate.live_blockers(pack, "photos", accept_stale=accept_stale)
    if errors:
        return "; ".join(errors)
    fb_post.photo_plan(pack, "<FB_PAGE_ID>", "v27.0")
    return ""


def _fb(argv: list[str], log: io.TextIOBase) -> str:
    """เรียก fb_post.main แล้วเก็บ output ลง log; คืนข้อความ error ('' = ไม่มี)"""
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            fb_post.main(argv)
    except Exception as exc:  # noqa: BLE001 - pack เดียวพังต้องไม่ล้มทั้ง batch
        error = fb_post.mask_secrets(f"{type(exc).__name__}: {exc}")
        log.write(f"$ fb_post {' '.join(argv)}\n{fb_post.mask_secrets(buf.getvalue())}{error}\n")
        return error
    out = fb_post.mask_secrets(buf.getvalue())
    log.write(f"$ fb_post {' '.join(argv)}\n{out}")
    try:
        data = json.loads(out)
    except ValueError:
        return out.strip()[-200:]
    return str(data.get("error") or "")


def _schedule(pack: Path, log: io.TextIOBase, accept_stale: bool = False) -> tuple[str | None, str]:
    """คืน (fb id, ปัญหา); มี id + ปัญหาว่าง = โพสต์และป้าย AI เรียบร้อย"""
    error = ""
    if not fb_post.already_scheduled(pack, "photos"):
        why = preflight(pack, accept_stale)
        if why:
            return None, why
        extra = ["--accept-stale-stock"] if accept_stale else []
        error = _fb(["photos", "--package", str(pack), "--live", *extra], log)
    post_id = fb_post.already_scheduled(pack, "photos")
    if not post_id:
        return None, error or "fb_post ไม่คืน post id"
    if fb_post._label_pending(pack):
        error = _fb(["ai-label", "--package", str(pack), "--live"], log)
        if fb_post._label_pending(pack):
            return post_id, f"ป้าย AI ยังไม่ติด (โพสต์สร้างแล้ว รันคำสั่งเดิมซ้ำได้): {error}"
    return post_id, ""


def fetch_scheduled(env: dict, log: io.TextIOBase) -> dict[str, dict]:
    """อ่าน scheduled_posts ครั้งเดียวต่อ batch (read-only)"""
    import requests

    page_id, version = env["FB_PAGE_ID"], env.get("FB_GRAPH_VERSION", "v27.0")
    with requests.Session() as s:
        token = fb_post.resolve_page_token(s, env["FB_PAGE_TOKEN"], page_id, version)
        body = s.get(f"{fb_post.GRAPH}/{version}/{page_id}/scheduled_posts", timeout=30, params={
            "fields": "id,message,scheduled_publish_time,attachments{subattachments}",
            "limit": 100, "access_token": token}).json()
    if "error" in body or "data" not in body:
        raise RuntimeError(fb_post.mask_secrets(json.dumps(body.get("error", body), ensure_ascii=False), token)[:200])
    log.write(f"scheduled_posts: {len(body['data'])} โพสต์\n")
    return {str(p.get("id")): p for p in body["data"]}


def compare(pack: Path, post: dict | None) -> tuple[list[str], str]:
    """เทียบโพสต์บน Page กับ pack; คืน (สิ่งที่ไม่ตรง, หมายเหตุ)"""
    if post is None:
        return ["ไม่พบโพสต์ใน scheduled_posts ของ Page"], ""
    bad, note = [], ""
    want_time = int(fb_post.package_time(pack).timestamp())
    if int(post.get("scheduled_publish_time") or 0) != want_time:
        bad.append(f"เวลาบน Page {post.get('scheduled_publish_time')} ไม่ตรง {want_time}")
    if str(post.get("message") or "").strip() != fb_post._caption(pack).strip():
        bad.append("caption บน Page ไม่ตรงกับ pack")
    attached = (post.get("attachments") or {}).get("data") or []
    subs = ((attached[0].get("subattachments") or {}).get("data") or []) if attached else []
    count, want = len(subs) or len(attached), len(fb_post._image_order(pack))
    if not subs and want > 1:
        note = "นับรูปไม่ได้"
    elif count != want:
        bad.append(f"รูปบน Page {count} ใบ (ต้อง {want})")
    return bad, note


def run(packs: list[Path], *, live: bool, log: io.TextIOBase, accept_stale: bool = False) -> list[tuple[Path, bool, str]]:
    """คืน [(pack, ผ่าน, ข้อความ)]"""
    rows: list[tuple[Path, bool, str]] = []
    created: list[tuple[Path, str, str]] = []
    for pack in dict.fromkeys(_find(p) for p in packs):
        try:
            if live:
                post_id, why = _schedule(pack, log, accept_stale)
                if post_id:
                    created.append((pack, post_id, why))
                else:
                    rows.append((pack, False, why))
                continue
            prev = fb_post.already_scheduled(pack, "photos") if pack.is_dir() else None
            if prev:
                pending = " ป้าย AI ค้าง" if fb_post._label_pending(pack) else ""
                rows.append((pack, True, f"ตั้งแล้ว id {prev}{pending} (ไม่สร้างซ้ำ)"))
                continue
            why = preflight(pack, accept_stale)
            rows.append((pack, not why, why or f"พร้อม ตั้ง {fb_post.package_time(pack):%d/%m %H:%M}"
                                               f" รูป {len(fb_post._image_order(pack))} ใบ"))
        except Exception as exc:  # noqa: BLE001
            rows.append((pack, False, fb_post.mask_secrets(f"{type(exc).__name__}: {exc}")))
    if not created:
        return rows

    env = fb_post.load_env()
    posts, read_error = None, ""
    try:
        posts = fetch_scheduled(env, log)
    except Exception as exc:  # noqa: BLE001
        read_error = fb_post.mask_secrets(f"{type(exc).__name__}: {exc}", env.get("FB_PAGE_TOKEN", ""))
    for pack, post_id, why in created:
        problems = [why] if why else []
        note = ""
        when = fb_post.package_time(pack)
        if when <= datetime.now(fb_post.TZ):
            note = "ถึงเวลาโพสต์แล้ว ไม่ verify"
        elif posts is None:
            problems.append(f"verify ไม่ได้: {read_error}")
        else:
            bad, note = compare(pack, posts.get(str(post_id)))
            problems += bad
        label = "" if why else " + ป้าย AI (API รับแล้ว)"
        text = "; ".join(problems) if problems else f"{when:%d/%m %H:%M}{label}{' ' + note if note else ''}"
        rows.append((pack, not problems, f"id {post_id} {text}"))
    return rows


def report(rows: list[tuple[Path, bool, str]], live: bool, log: Path) -> list[str]:
    passed = sum(1 for _, ok, _ in rows if ok)
    mode = "LIVE" if live else "dry-run (ไม่ยิง FB)"
    head = [f"schedule-batch {mode}: ผ่าน {passed}/{len(rows)}"]
    if not live:
        tail = ["ยิงจริง: เพิ่ม --live (ต้องได้ OK จาก STP)"]
    elif passed == len(rows):
        tail = ["ต่อไป: pipeline.py mark-scheduled --date <YYYY-MM-DD>"]
    else:
        tail = ["แก้ตามเหตุผลแล้วรันคำสั่งเดิมซ้ำได้ โพสต์ที่มี id แล้วจะไม่ถูกสร้างใหม่"]
    tail.append(f"log: {log}")
    body = [f"  {'OK  ' if ok else 'FAIL'} {p.name} - {' '.join(text.split())[:200]}"
            for p, ok, text in sorted(rows, key=lambda r: r[1])]   # FAIL ขึ้นก่อน
    room = MAX_LINES - len(head) - len(tail)
    if len(body) > room:
        body = body[: room - 1] + [f"  ... อีก {len(body) - room + 1} pack ดูใน log"]
    return head + body + tail


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("packs", nargs="+", type=Path)
    ap.add_argument("--live", action="store_true", help="ตั้งเวลาจริงบน Facebook (ต้องได้ OK จาก STP)")
    ap.add_argument("--accept-stale-stock", action="store_true",
                    help="ยอมรับข้อมูลสต็อกเก่า/ไม่มี (หลัง STP เช็คหน้าร้านเอง; ของหมดข้ามไม่ได้)")
    args = ap.parse_args(argv)

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log = LOG_DIR / f"schedule_batch-{datetime.now(fb_post.TZ):%Y%m%d-%H%M%S}.log"
    with (LOG_DIR / "schedule_batch.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("schedule-batch: มีอีกรอบกำลังรันอยู่ รอให้จบก่อน")
            return 1
        with log.open("a", encoding="utf-8") as f:
            rows = run(args.packs, live=args.live, log=f, accept_stale=args.accept_stale_stock)
            f.write("".join(f"{p}: {'OK' if ok else 'FAIL'} {text}\n" for p, ok, text in rows))
    print("\n".join(report(rows, args.live, log)))
    return 0 if all(ok for _, ok, _ in rows) else 1


if __name__ == "__main__":
    from scripts.run_log import run_logged

    def _entry() -> None:
        raise SystemExit(main())

    run_logged("schedule_batch", _entry)
