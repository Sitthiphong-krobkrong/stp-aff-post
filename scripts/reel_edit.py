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
        [--opacity 0.60] [--no-logo] [--no-auto-trim]
        [--music TRACK.mp3]   # เพลงคลอเบาๆ ใต้เสียงพูด ใช้เฉพาะเพลงที่ license ใช้เชิงพาณิชย์ได้ (CC0)
    หลายช็อต + ไม่ใส่ --trim = ตัดเวลาว่างรอบเสียงพูดเอง ; ไม่ใส่ --opacity = เลือก 0.45/0.60 จากความรกของมุมโลโก้
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import reel_analyze  # noqa: E402
from scripts.reel_final import FPS, H, HOLD_S, TIMEOUT_S, W, _ffprobe  # noqa: E402

LOGO = ROOT / "assets" / "images" / "logo" / "stp-picks-blue-transparent.png"
LOGO_PX, LOGO_MARGIN = 110, 24      # STP อนุมัติ 24 ธ.ค.: ชิดมุมซ้ายบน
LOGO_OPACITY = 0.45                 # ปกติ 0.45 ; พื้นหลังรก/หน้าต่างสว่าง 0.60
LOGO_OPACITY_BUSY = 0.60
LEAD_FIRST_S, LEAD_NEXT_S, TAIL_S = 0.5, 1.5, 0.3   # เผื่อก่อน/หลังเสียงพูด ; ช็อตหลังเริ่มกลางแอ็กชัน เผื่อหัวมากกว่า
_SHOT_RE = re.compile(r"^shot[-_ ]?(\d+)(?:[-_ ]*[v(]?(\d+)\)?)?\.[A-Za-z0-9]+$", re.IGNORECASE)
OVERRIDE_FILE = "edit.txt"          # ไม่บังคับ: บรรทัด "shot1.mp4 0.9:7.4" และ "opacity 0.60"
VOICE_LUFS = -15                    # เสียงพูดสุดท้ายของ Reel (Reel ที่ทำมือ -14.9 ถึง -16.5)
MUSIC_LUFS = -26                    # เพลงพื้นหลังคงที่ตลอดคลิป ต่ำกว่าเสียงพูด ~11 dB ; ตอนพูดถูกกดลงอีกเล็กน้อย (~3 dB)
MUSIC_FADE_IN_S, MUSIC_FADE_OUT_S = 1.5, 1.5
AUDIO_RATE = 48000
FADE_S = 0.05                       # fade ที่รอยต่อ กันเสียงป๊อป
_LIMIT = "alimiter=limit=0.89:level=false"
_LOUDNORM_DYNAMIC = f"loudnorm=I={VOICE_LUFS}:TP=-1.5:LRA=11"   # สำรองเมื่อวัดไม่ได้ (ปรับระดับแบบ dynamic ทำให้เสียงเบาลงในช่วงพูดดัง)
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


def pick_shots(names: list[str]) -> list[str] | None:
    """เลือกไฟล์ที่ตั้งชื่อเป็นช็อต (shot1, shot2 ...) ตามลำดับช็อต ; ช็อตที่ทำใหม่ (shot1-v2, shot1 (2)) ใช้ตัวใหม่สุด
    คืน None เมื่อมีช็อตไม่ถึง 2 หมายเลข (ใช้พฤติกรรมเดิม: คลิปล่าสุดตัวเดียว)"""
    best: dict[int, tuple[int, str]] = {}
    for name in names:
        m = _SHOT_RE.match(name)
        if m:
            key = (int(m.group(2) or 0), name)
            n = int(m.group(1))
            if n not in best or key > best[n]:
                best[n] = key
    if len(best) < 2:
        return None
    return [best[n][1] for n in sorted(best)]


def parse_overrides(text: str) -> tuple[dict[str, str], float | None]:
    """อ่าน edit.txt -> ({ชื่อไฟล์: START:END}, opacity) ; บรรทัดผิดรูปแบบ = ValueError"""
    trims: dict[str, str] = {}
    opacity: float | None = None
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 2:
            raise ValueError(f"{OVERRIDE_FILE}: บรรทัดผิดรูปแบบ '{line}'")
        if parts[0].lower() == "opacity":
            try:
                opacity = float(parts[1])
            except ValueError:
                raise ValueError(f"{OVERRIDE_FILE}: opacity ต้องเป็นตัวเลข '{parts[1]}'") from None
        else:
            trims[parts[0]] = parts[1]
    return trims, opacity


def auto_trim_spec(shot: Path, index: int) -> str | None:
    """ตัดเวลาว่างรอบเสียงพูด ; ไม่มีเสียงพูดชัด = None (เก็บช็อตเต็ม)"""
    span = reel_analyze.speech_span(shot)
    if span is None:
        return None
    lead = LEAD_FIRST_S if index == 0 else LEAD_NEXT_S
    return f"{max(span[0] - lead, 0):.2f}:{span[1] + TAIL_S:.2f}"


def auto_opacity(shots: list[Path]) -> float:
    """มุมซ้ายบนรก (หน้าต่างสว่าง/ของเยอะ) ในช็อตใดช็อตหนึ่ง = 0.60 ; อ่านไม่ได้ = 0.45"""
    vals = [v for v in (reel_analyze.corner_texture(s) for s in shots) if v is not None]
    return LOGO_OPACITY_BUSY if vals and max(vals) >= reel_analyze.BUSY_GRAD else LOGO_OPACITY


def _loudnorm(measured: dict | None) -> str:
    """รอบสอง (linear) ใช้ค่าที่วัดแล้ว = เพิ่ม/ลดเสียงทั้งคลิปด้วย gain คงที่ ไม่บีบ dynamics ; วัดไม่ได้ = dynamic"""
    if not measured:
        return _LOUDNORM_DYNAMIC
    return (f"loudnorm=I={VOICE_LUFS}:TP=-1.5:LRA=11:measured_I={measured['input_i']}:measured_TP={measured['input_tp']}:"
            f"measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}:"
            f"offset={measured['target_offset']}:linear=true")


def _inputs(segments: list[dict]) -> list[str]:
    argv: list[str] = []
    for s in segments:
        if s["still"]:
            argv += ["-loop", "1", "-framerate", str(FPS), "-t", f"{HOLD_S}"]
        argv += ["-i", str(s["path"])]
    return argv


def _audio_graph(segments: list[dict]) -> tuple[list[str], bool]:
    """ฟิลเตอร์เสียงต่อช็อต -> [a0].. ; (graph, มีเสียงจริงอย่างน้อย 1 ช็อต)"""
    graph, any_audio = [], False
    for i, s in enumerate(segments):
        dur = s["end"] - s["start"]
        if s["has_audio"] and not s["still"]:
            any_audio = True
            fade_out = max(dur - FADE_S, 0)
            graph.append(f"[{i}:a]atrim={s['start']}:{s['end']},asetpts=PTS-STARTPTS,aresample={AUDIO_RATE},"
                         f"aformat=channel_layouts=stereo,afade=t=in:d={FADE_S},afade=t=out:st={fade_out:.3f}:d={FADE_S}[a{i}]")
        else:
            graph.append(f"{_SILENT},atrim=0:{dur:.3f},asetpts=PTS-STARTPTS[a{i}]")
    return graph, any_audio


def build_measure_argv(segments: list[dict]) -> list[str]:
    """รอบแรกของ loudnorm: วัดเสียงพูดรวมทั้งคลิป (ไม่เข้ารหัสวิดีโอ) ผล JSON อยู่ใน stderr"""
    graph, _ = _audio_graph(segments)
    n = len(segments)
    graph.append("".join(f"[a{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1,"
                 f"loudnorm=I={VOICE_LUFS}:TP=-1.5:LRA=11:print_format=json[o]")
    return ["ffmpeg", "-y", "-v", "info", "-nostats", *_inputs(segments), "-filter_complex", ";".join(graph),
            "-map", "[o]", "-f", "null", "-"]


def parse_measure(stderr: str) -> dict | None:
    """ดึงบล็อก JSON ของ loudnorm จาก stderr ; ไม่ครบ/ค่าไม่ใช่ตัวเลข (-inf = เงียบ) = None"""
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr or "", re.S)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
        for key in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset"):
            float(data[key])
            if data[key] in ("-inf", "inf", "nan"):
                return None
    except (ValueError, KeyError):
        return None
    return data


def build_argv(segments: list[dict], out: Path, *, logo: Path | None, opacity: float,
               music: Path | None = None, measured: dict | None = None) -> list[str]:
    """segments: {path, still: bool, start, end, has_audio} ตามลำดับเล่น ; measured = ผลวัดรอบแรก (ไม่บังคับ)"""
    argv = ["ffmpeg", "-y", "-v", "error", *_inputs(segments)]
    graph, any_audio = _audio_graph(segments)
    joined = []
    for i, s in enumerate(segments):
        fit = _FIT if s["still"] else f"trim={s['start']}:{s['end']},setpts=PTS-STARTPTS,{_FIT}"
        graph.append(f"[{i}:v]{fit}[v{i}]")
        joined.append(f"[v{i}][a{i}]")
    n = len(segments)
    graph.append(f"{''.join(joined)}concat=n={n}:v=1:a=1[vc][ac]")
    if logo is not None:
        argv += ["-i", str(logo)]
        graph.append(f"[{n}:v]scale={LOGO_PX}:{LOGO_PX}:flags=lanczos,format=rgba,colorchannelmixer=aa={opacity}[lg]")
        graph.append(f"[vc][lg]overlay=x={LOGO_MARGIN}:y={LOGO_MARGIN}[v]")
    else:
        graph.append("[vc]null[v]")
    voice = f"{_loudnorm(measured)},{_LIMIT}" if any_audio else "anull"
    if music is None:
        graph.append(f"[ac]{voice}[a]")
    else:
        # เพลงวนจนครบความยาว ปรับให้ระดับนิ่งตลอดคลิป (ตัดเงียบหัวเพลง + dynaudnorm) ; เสียงพูดกดเพลงลงเล็กน้อย
        total = sum(sg["end"] - sg["start"] for sg in segments)
        mi = n + (1 if logo is not None else 0)
        argv += ["-stream_loop", "-1", "-i", str(music)]
        fade_at = max(total - MUSIC_FADE_OUT_S, 0)
        graph.append(f"[ac]{voice},asplit=2[vo][vk]")
        graph.append(f"[{mi}:a]aresample={AUDIO_RATE},aformat=sample_fmts=fltp:channel_layouts=stereo,"
                     f"silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.1,"
                     f"atrim=0:{total:.3f},asetpts=PTS-STARTPTS,dynaudnorm=f=400:g=21:p=0.9:m=10,"
                     f"loudnorm=I={MUSIC_LUFS}:TP=-3:LRA=5,"
                     f"afade=t=in:d={MUSIC_FADE_IN_S},afade=t=out:st={fade_at:.3f}:d={MUSIC_FADE_OUT_S}[mu]")
        graph.append("[mu][vk]sidechaincompress=threshold=0.08:ratio=2:attack=100:release=900[md]")
        graph.append(f"[vo][md]amix=inputs=2:duration=first:normalize=0,{_LIMIT}[a]")
    return argv + ["-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]",
                   "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-ar", str(AUDIO_RATE), "-b:a", "192k", "-movflags", "+faststart", str(out)]


def edit(shots: list[Path], out: Path, *, trims: list[str | None] | None = None, start: Path | None = None,
         end: Path | None = None, logo: bool = True, opacity: float | None = None, auto_trim: bool = False,
         music: Path | None = None, runner=subprocess.run) -> None:
    """สร้าง out ; ล้มเหลว = RuntimeError / ValueError
    opacity None = เลือกเองจากความรกของมุมซ้ายบน ; auto_trim = ตัดรอบเสียงพูด เฉพาะช็อตที่ไม่ได้ระบุ trim"""
    if not shots:
        raise ValueError("ต้องมีคลิปอย่างน้อย 1 ช็อต")
    trims = list(trims or [])
    if len(trims) > len(shots):
        raise ValueError(f"--trim {len(trims)} ตัว แต่มี {len(shots)} ช็อต")
    trims += [None] * (len(shots) - len(trims))
    if opacity is not None and not 0 < opacity <= 1:
        raise ValueError("--opacity ต้องอยู่ในช่วง 0-1")
    if logo and not LOGO.exists():
        raise RuntimeError(f"ไม่พบไฟล์โลโก้ {LOGO}")
    if runner is subprocess.run and not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        raise RuntimeError("ไม่พบ ffmpeg (brew install ffmpeg)")
    for p in (*shots, *(x for x in (start, end, music) if x)):
        if not Path(p).exists():
            raise RuntimeError(f"ไม่พบไฟล์ {p}")
    segments: list[dict] = []
    if start:
        segments.append({"path": start, "still": True, "start": 0.0, "end": HOLD_S, "has_audio": False})
    for idx, (shot, spec) in enumerate(zip(shots, trims)):
        dur = float(_ffprobe(shot, "-show_entries", "format=duration", runner=runner) or 0)
        if dur <= 0:
            raise RuntimeError(f"คลิปไม่มีความยาว: {shot}")
        has_audio = bool(_ffprobe(shot, "-select_streams", "a", "-show_entries", "stream=index", runner=runner))
        if spec is None and auto_trim:
            spec = auto_trim_spec(shot, idx)
        s, e = parse_trim(spec, dur)
        segments.append({"path": shot, "still": False, "start": s, "end": e, "has_audio": has_audio})
    if end:
        segments.append({"path": end, "still": True, "start": 0.0, "end": HOLD_S, "has_audio": False})
    if logo and opacity is None:
        opacity = auto_opacity(list(shots))
    measured = None
    if any(sg["has_audio"] and not sg["still"] for sg in segments):
        try:
            probe = runner(build_measure_argv(segments), capture_output=True, text=True, timeout=TIMEOUT_S)
            measured = parse_measure(getattr(probe, "stderr", "")) if probe.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            measured = None
    proc = runner(build_argv(segments, out, logo=LOGO if logo else None, opacity=opacity or LOGO_OPACITY,
                             music=music, measured=measured),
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
    ap.add_argument("--opacity", type=float, default=None, help="ความทึบโลโก้ (ไม่ใส่ = เลือกเอง 0.45 / 0.60 ฉากรก)")
    ap.add_argument("--no-auto-trim", action="store_true", help="ไม่ตัดรอบเสียงพูดเอง (ช็อตที่ไม่มี --trim เก็บเต็ม)")
    ap.add_argument("--music", type=Path, help="เพลงพื้นหลัง (วนอัตโนมัติ, เสียงพูดดังเท่าเดิม, เพลงเบาลงตอนพูด, fade ท้าย)")
    ap.add_argument("--no-logo", action="store_true")
    a = ap.parse_args(argv)
    try:
        edit(a.shots, a.out, trims=a.trim, start=a.start, end=a.end, logo=not a.no_logo, opacity=a.opacity,
             auto_trim=len(a.shots) > 1 and not a.no_auto_trim, music=a.music)
    except (RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"ผิดพลาด: {exc}", file=sys.stderr)
        return 1
    print(f"เสร็จ: {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
