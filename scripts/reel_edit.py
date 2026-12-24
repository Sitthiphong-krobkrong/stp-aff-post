"""
reel_edit — คำสั่งเดียวตัด Reel: ต่อช็อต + ปรับเสียง + ใส่โลโก้ STP Picks -> พร้อมโพสต์

ต่อคลิป 1..N ช็อต (ตัดหัวท้ายได้) + รูป Start/End นิ่งหัวท้าย (ไม่ใส่ก็ได้) เป็น 9:16 1080x1920
เสียง: ทุกช็อตเข้ารูปเดียวกัน (48 kHz stereo) fade สั้นๆ ที่รอยต่อกันเสียงป๊อป แล้ว loudnorm -16 LUFS + limiter
โลโก้: มุมซ้ายบน 110 px ห่างขอบ 24 px (ค่าที่ STP อนุมัติ 24 ธ.ค.) ; ฉากรก/หน้าต่างสว่างใช้ --opacity 0.60
ไฟล์ต้นฉบับไม่ถูกแก้ ; ต้องมี ffmpeg

Usage:
    python3 scripts/reel_edit.py SHOT1.mp4 SHOT2.mp4 -o OUT.mp4
        [--trim 0.8:7.0 --trim 0.1:8.8]      # ต่อช็อต ตามลำดับ (START:END วินาที; ปล่อยว่างได้ เช่น 0.8: หรือ :7.0)
        [--start START.png] [--end END.png]  # รูปนิ่งหัว/ท้าย 2 วิ
        [--opacity 0.45] [--no-logo]
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.reel_final import FPS, H, HOLD_S, TIMEOUT_S, W, _ffprobe  # noqa: E402

LOGO = ROOT / "assets" / "images" / "logo" / "stp-picks-blue-transparent.png"
LOGO_PX, LOGO_MARGIN = 110, 24      # STP อนุมัติ 24 ธ.ค.: ชิดมุมซ้ายบน
LOGO_OPACITY = 0.45                 # ปกติ 0.45 ; พื้นหลังรก/หน้าต่างสว่าง 0.60
AUDIO_RATE = 48000
FADE_S = 0.05                       # fade ที่รอยต่อ กันเสียงป๊อป
LOUDNORM = "loudnorm=I=-16:TP=-1.5:LRA=11,alimiter=limit=0.89:level=false"
_FIT = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS},format=yuv420p"
_SILENT = f"anullsrc=r={AUDIO_RATE}:cl=stereo"


def parse_trim(spec: str | None, duration: float) -> tuple[float, float]:
    """'0.8:7.0' / '0.8:' / ':7.0' / None -> (start, end) ; ผิด/เกินความยาว = ValueError"""
    start, end = 0.0, duration
    if spec:
        if spec.count(":") != 1:
            raise ValueError(f"--trim ต้องเป็น START:END เช่น 0.8:7.0 (ได้ '{spec}')")
        a, b = spec.split(":")
        try:
            start = float(a) if a else 0.0
            end = float(b) if b else duration
        except ValueError:
            raise ValueError(f"--trim ต้องเป็นตัวเลข (ได้ '{spec}')") from None
    end = min(end, duration)
    if start < 0 or end - start < 0.2:
        raise ValueError(f"--trim '{spec}' ใช้ไม่ได้กับคลิปยาว {duration:.2f} วิ")
    return start, end


def build_argv(segments: list[dict], out: Path, *, logo: Path | None, opacity: float) -> list[str]:
    """segments: {path, still: bool, start, end, has_audio} ตามลำดับเล่น"""
    argv = ["ffmpeg", "-y", "-v", "error"]
    for s in segments:
        if s["still"]:
            argv += ["-loop", "1", "-framerate", str(FPS), "-t", f"{HOLD_S}"]
        argv += ["-i", str(s["path"])]
    graph, joined, any_audio = [], [], False
    for i, s in enumerate(segments):
        dur = s["end"] - s["start"]
        if s["still"]:
            graph.append(f"[{i}:v]{_FIT}[v{i}]")
        else:
            graph.append(f"[{i}:v]trim={s['start']}:{s['end']},setpts=PTS-STARTPTS,{_FIT}[v{i}]")
        if s["has_audio"] and not s["still"]:
            any_audio = True
            fade_out = max(dur - FADE_S, 0)
            graph.append(f"[{i}:a]atrim={s['start']}:{s['end']},asetpts=PTS-STARTPTS,aresample={AUDIO_RATE},"
                         f"aformat=channel_layouts=stereo,afade=t=in:d={FADE_S},afade=t=out:st={fade_out:.3f}:d={FADE_S}[a{i}]")
        else:
            graph.append(f"{_SILENT},atrim=0:{dur:.3f},asetpts=PTS-STARTPTS[a{i}]")
        joined.append(f"[v{i}][a{i}]")
    n = len(segments)
    graph.append(f"{''.join(joined)}concat=n={n}:v=1:a=1[vc][ac]")
    if logo is not None:
        argv += ["-i", str(logo)]
        graph.append(f"[{n}:v]scale={LOGO_PX}:{LOGO_PX}:flags=lanczos,format=rgba,colorchannelmixer=aa={opacity}[lg]")
        graph.append(f"[vc][lg]overlay=x={LOGO_MARGIN}:y={LOGO_MARGIN}[v]")
    else:
        graph.append("[vc]null[v]")
    graph.append(f"[ac]{LOUDNORM}[a]" if any_audio else "[ac]anull[a]")
    return argv + ["-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]",
                   "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-ar", str(AUDIO_RATE), "-b:a", "192k", "-movflags", "+faststart", str(out)]


def edit(shots: list[Path], out: Path, *, trims: list[str | None] | None = None, start: Path | None = None,
         end: Path | None = None, logo: bool = True, opacity: float = LOGO_OPACITY, runner=subprocess.run) -> None:
    """สร้าง out ; ล้มเหลว = RuntimeError / ValueError"""
    if not shots:
        raise ValueError("ต้องมีคลิปอย่างน้อย 1 ช็อต")
    trims = list(trims or [])
    if len(trims) > len(shots):
        raise ValueError(f"--trim {len(trims)} ตัว แต่มี {len(shots)} ช็อต")
    trims += [None] * (len(shots) - len(trims))
    if not 0 < opacity <= 1:
        raise ValueError("--opacity ต้องอยู่ในช่วง 0-1")
    if logo and not LOGO.exists():
        raise RuntimeError(f"ไม่พบไฟล์โลโก้ {LOGO}")
    if runner is subprocess.run and not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        raise RuntimeError("ไม่พบ ffmpeg (brew install ffmpeg)")
    for p in (*shots, *(x for x in (start, end) if x)):
        if not Path(p).exists():
            raise RuntimeError(f"ไม่พบไฟล์ {p}")
    segments: list[dict] = []
    if start:
        segments.append({"path": start, "still": True, "start": 0.0, "end": HOLD_S, "has_audio": False})
    for shot, spec in zip(shots, trims):
        dur = float(_ffprobe(shot, "-show_entries", "format=duration", runner=runner) or 0)
        if dur <= 0:
            raise RuntimeError(f"คลิปไม่มีความยาว: {shot}")
        has_audio = bool(_ffprobe(shot, "-select_streams", "a", "-show_entries", "stream=index", runner=runner))
        s, e = parse_trim(spec, dur)
        segments.append({"path": shot, "still": False, "start": s, "end": e, "has_audio": has_audio})
    if end:
        segments.append({"path": end, "still": True, "start": 0.0, "end": HOLD_S, "has_audio": False})
    proc = runner(build_argv(segments, out, logo=LOGO if logo else None, opacity=opacity),
                  capture_output=True, text=True, timeout=TIMEOUT_S)
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg: " + (proc.stderr or "").strip()[-300:])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="ต่อช็อต + ปรับเสียง + ใส่โลโก้ เป็น Reel พร้อมโพสต์")
    ap.add_argument("shots", nargs="+", type=Path, help="คลิปแต่ละช็อต ตามลำดับ")
    ap.add_argument("-o", "--out", required=True, type=Path)
    ap.add_argument("--trim", action="append", default=[], help="START:END ต่อช็อต (ซ้ำได้ ตามลำดับช็อต)")
    ap.add_argument("--start", type=Path, help="รูปนิ่งหัวคลิป 2 วิ")
    ap.add_argument("--end", type=Path, help="รูปนิ่งท้ายคลิป 2 วิ")
    ap.add_argument("--opacity", type=float, default=LOGO_OPACITY, help="ความทึบโลโก้ (0.45 ปกติ, 0.60 ฉากรก)")
    ap.add_argument("--no-logo", action="store_true")
    a = ap.parse_args(argv)
    try:
        edit(a.shots, a.out, trims=a.trim, start=a.start, end=a.end, logo=not a.no_logo, opacity=a.opacity)
    except (RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"ผิดพลาด: {exc}", file=sys.stderr)
        return 1
    print(f"เสร็จ: {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
