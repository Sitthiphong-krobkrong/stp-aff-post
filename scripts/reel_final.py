"""
reel_final — ต่อคลิป Reel เป็น final.mp4 ผ่าน reel_edit (ใส่โลโก้ + ปรับเสียง -16 LUFS)
คลิปเดียว: รูป Start 2 วิ + คลิป + รูป End 2 วิ (9:16) ; 2 ช็อตขึ้นไป (shots=): ต่อช็อตตรงๆ
เสียงของคลิปเก็บไว้ (Meta มีพากย์) ช่วงภาพนิ่งเป็นเสียงเงียบ ; ไฟล์ต้นฉบับไม่ถูกแก้ ; ต้องมี ffmpeg

Usage: python3 scripts/reel_final.py START.png CLIP.mp4 END.png OUT.mp4
       (หลายช็อต/trim/ความทึบโลโก้ ใช้ scripts/reel_edit.py)
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HOLD_S = 2.0
W, H, FPS = 1080, 1920, 30
TIMEOUT_S = 300
# cover + crop ให้เต็มจอ 9:16 เหมือน Flow (รูป gen อาจเป็น 2:3) ; รูปเป็น text-free จึงตัดขอบได้
_FIT = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS},format=yuv420p"


def _ffprobe(video: Path, *args: str, runner) -> str:
    proc = runner(["ffprobe", "-v", "error", *args, "-of", "csv=p=0", str(video)],
                  capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError("อ่านคลิปไม่ได้: " + (proc.stderr or "").strip()[-160:])
    return (proc.stdout or "").strip()


def stitch(start: Path, clip: Path, end: Path, out: Path, *, runner=subprocess.run,
           shots: list[Path] | None = None, trims: list[str | None] | None = None,
           opacity: float | None = None) -> None:
    """สร้าง out ผ่าน reel_edit (ต่อ + ปรับเสียง + โลโก้) ; ล้มเหลว = raise RuntimeError
    คลิปเดียว = รูป Start 2 วิ + คลิป + รูป End 2 วิ (ไม่ trim) ; shots 2 ช็อตขึ้นไป = ต่อช็อตตรงๆ ไม่ใส่รูปนิ่ง
    ตัดเวลาว่างรอบเสียงพูดเอง (trims ระบุทับได้) ; opacity None = เลือกเองตามความรกของมุมโลโก้"""
    from scripts import reel_edit   # import ตอนเรียก: reel_edit เองก็ import ค่าคงที่จากไฟล์นี้
    if shots and len(shots) > 1:
        reel_edit.edit(list(shots), out, trims=trims, opacity=opacity, auto_trim=True, runner=runner)
    else:
        reel_edit.edit([clip], out, start=start, end=end, opacity=opacity, runner=runner)


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    stitch(*(Path(a) for a in sys.argv[1:]))
