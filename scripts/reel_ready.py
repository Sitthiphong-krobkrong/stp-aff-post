"""
reel_ready — หาโฟลเดอร์ Reel ที่พร้อมโพสต์ (2-ready/<YYYY-MM-DD>-<ชื่อ>/final.mp4) + เช็ค caption Shopee Video
ดู local mirror (output/reels-drive) ก่อน ; วันที่ไม่เจอค่อยอ่าน Drive (read-only) เพราะ watcher ย้ายของบน Drive เท่านั้น
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from scripts.caption_lint import lint_shopee_video
from scripts.drive_sync import FINAL_NAME, READY_DIR, dest_base, remote_state

LOCAL_READY = Path("output/reels-drive") / READY_DIR
CAPTION_NAME = "caption-shopee-video.txt"


def _local(root: Path) -> dict[str, str | None]:
    """{ชื่อโฟลเดอร์ที่มี final.mp4: caption หรือ None}"""
    out: dict[str, str | None] = {}
    for d in sorted(root.glob("*")) if root.is_dir() else []:
        if (d / FINAL_NAME).is_file():
            cap = d / CAPTION_NAME
            out[d.name] = cap.read_text(encoding="utf-8-sig") if cap.is_file() else None
    return out


def _remote(dates: list[str], runner) -> dict[str, str | None]:
    """เหมือน _local แต่อ่านจาก Drive เฉพาะวันที่ขอ ; อ่านไม่ได้ = ว่าง (เตือนตามปกติ)"""
    if runner is subprocess.run and not shutil.which("rclone"):
        return {}
    out: dict[str, str | None] = {}
    try:
        base = dest_base()
        where, videos = remote_state(runner=runner, base=base)
        for name, subs in videos.items():
            if where[name] != READY_DIR or name[:10] not in dates or FINAL_NAME not in subs.get("", []):
                continue
            proc = runner(["rclone", "cat", f"{base}/{READY_DIR}/{name}/{CAPTION_NAME}"],
                          capture_output=True, text=True, encoding="utf-8", timeout=60)
            out[name] = proc.stdout if proc.returncode == 0 else None
    except (subprocess.TimeoutExpired, OSError, RuntimeError):
        return {}
    return out


def check_reels(dates: list[str], today: str, root: Path = LOCAL_READY, *, runner=subprocess.run) -> dict:
    """คืน {"video": {date: ชื่อโฟลเดอร์ | None}, "warnings": {ชื่อโฟลเดอร์: [ปัญหา caption]}}
    เช็ค caption ทุก Reel ตั้งแต่วันนี้เป็นต้นไป ไม่ใช่แค่วันที่ขอ"""
    folders = _local(root)
    missing = [d for d in dates if not any(n.startswith(f"{d}-") for n in folders)]
    if missing:
        folders.update(_remote(missing, runner))
    video = {d: next((n for n in sorted(folders) if n.startswith(f"{d}-")), None) for d in dates}
    warnings = {}
    for name, caption in sorted(folders.items()):
        if name[:10] < today:
            continue
        problems = [f"ไม่มี {CAPTION_NAME}"] if caption is None else lint_shopee_video(caption)
        if problems:
            warnings[name] = problems
    return {"video": video, "warnings": warnings}
