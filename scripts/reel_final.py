"""
reel_final — ต่อคลิป Reel เป็น final.mp4: รูป Start 2 วิ + คลิป + รูป End 2 วิ (9:16)
เสียงของคลิปเก็บไว้ (Meta มีพากย์) ช่วงภาพนิ่งเป็นเสียงเงียบ ; ไฟล์ต้นฉบับไม่ถูกแก้ ; ต้องมี ffmpeg

Usage: python3 scripts/reel_final.py START.png CLIP.mp4 END.png OUT.mp4
"""
from __future__ import annotations

import shutil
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


def build_argv(start: Path, clip: Path, end: Path, out: Path, *, duration: float, has_audio: bool) -> list[str]:
    total = duration + 2 * HOLD_S
    still = ["-loop", "1", "-framerate", str(FPS), "-t", f"{HOLD_S}"]
    argv = ["ffmpeg", "-y", "-v", "error", *still, "-i", str(start), "-i", str(clip), *still, "-i", str(end)]
    graph = [f"[{i}:v]{_FIT}[v{i}]" for i in range(3)] + ["[v0][v1][v2]concat=n=3:v=1:a=0[v]"]
    if has_audio:
        ms = int(HOLD_S * 1000)
        graph.append(f"[1:a]atrim=0:{duration},aresample=48000,adelay={ms}:all=1,apad,atrim=0:{total}[a]")
    else:
        argv += ["-f", "lavfi", "-t", f"{total}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
        graph.append("[3:a]anull[a]")
    return argv + ["-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]",
                   "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "128k",
                   "-movflags", "+faststart", "-t", f"{total}", str(out)]


def stitch(start: Path, clip: Path, end: Path, out: Path, *, runner=subprocess.run) -> None:
    """สร้าง out ; ล้มเหลว = raise RuntimeError"""
    if runner is subprocess.run and not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        raise RuntimeError("ไม่พบ ffmpeg (brew install ffmpeg)")
    duration = float(_ffprobe(clip, "-show_entries", "format=duration", runner=runner) or 0)
    if duration <= 0:
        raise RuntimeError("คลิปไม่มีความยาว")
    has_audio = bool(_ffprobe(clip, "-select_streams", "a", "-show_entries", "stream=index", runner=runner))
    proc = runner(build_argv(start, clip, end, out, duration=duration, has_audio=has_audio),
                  capture_output=True, text=True, timeout=TIMEOUT_S)
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg: " + (proc.stderr or "").strip()[-200:])


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    stitch(*(Path(a) for a in sys.argv[1:]))
