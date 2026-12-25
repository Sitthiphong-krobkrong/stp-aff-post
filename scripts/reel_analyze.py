"""
reel_analyze — วัดคลิป Reel เพื่อตัดสินใจอัตโนมัติ (ไม่แก้ไฟล์)
  speech_span : ช่วงที่มีเสียงพูด (วิ) เพื่อตัดเวลาว่างหัวท้ายช็อต
  corner_texture : ความรกของมุมซ้ายบน (ใต้โลโก้) เพื่อเลือกความทึบโลโก้

ทั้งคู่ไม่ raise: อ่านคลิปไม่ได้/ไม่มีเสียง = None (ผู้เรียกใช้ค่าเริ่มต้น: เก็บช็อตเต็ม / โลโก้ 45%)
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

HOP_S = 0.05
SR = 16000
RISE_DB = 12.0         # เสียงพูดต้องดังกว่าพื้นเสียงห้อง (percentile 10) อย่างน้อยเท่านี้
MIN_LEVEL_DB = -45.0   # ต่ำกว่านี้ไม่นับเป็นเสียงพูดเสมอ
MERGE_GAP_S = 0.5      # เว้นช่วงสั้นกว่านี้ = ประโยคเดียวกัน
MIN_BURST_S = 0.15     # ตัดเสียงกระแทกสั้นๆ (เสียงวางของ)
MIN_SPEECH_S = 0.6     # พูดรวมสั้นกว่านี้ = ไม่ถือว่ามีเสียงพูด
BUSY_GRAD = 3.0        # ค่า texture มุมซ้ายบนตั้งแต่นี้ = ฉากรก (วัดจาก 5 Reel จริง: รก 5.0-7.7, ไม่รก <= 1.4)
CORNER_PX, CORNER_MARGIN = 110, 24
_TIMEOUT_S = 120


def _run(argv: list[str]) -> bytes:
    proc = subprocess.run(argv, capture_output=True, timeout=_TIMEOUT_S, check=False)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or b"").decode("utf-8", "replace")[-160:])
    return proc.stdout


def speech_span_from_levels(levels_db: np.ndarray) -> tuple[float, float] | None:
    """levels_db = ระดับเสียง dB ต่อช่วง HOP_S -> (เริ่ม, จบ) วินาที ของเสียงพูดทั้งหมด"""
    if len(levels_db) < 4:
        return None
    thr = max(float(np.percentile(levels_db, 10)) + RISE_DB, MIN_LEVEL_DB)
    idx = np.flatnonzero(levels_db > thr)
    if len(idx) == 0:
        return None
    runs, start, prev = [], int(idx[0]), int(idx[0])
    for i in map(int, idx[1:]):
        if (i - prev) * HOP_S > MERGE_GAP_S:
            runs.append((start, prev))
            start = i
        prev = i
    runs.append((start, prev))
    runs = [(a * HOP_S, (b + 1) * HOP_S) for a, b in runs if (b - a + 1) * HOP_S >= MIN_BURST_S]
    if not runs or runs[-1][1] - runs[0][0] < MIN_SPEECH_S:
        return None
    return runs[0][0], runs[-1][1]


def speech_span(video: Path) -> tuple[float, float] | None:
    try:
        raw = _run(["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"])
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        return None
    x = np.frombuffer(raw, np.int16).astype(np.float64) / 32768
    n = int(SR * HOP_S)
    k = len(x) // n
    if k == 0:
        return None
    rms = np.sqrt((x[: k * n].reshape(k, n) ** 2).mean(axis=1) + 1e-12)
    return speech_span_from_levels(20 * np.log10(rms))


def corner_texture(video: Path, *, samples: int = 12) -> float | None:
    """ค่าเฉลี่ย gradient ของพิกเซลในกรอบโลโก้ (มุมซ้ายบน บนเฟรม 1080x1920) ; สูง = ฉากรก โลโก้จางจะอ่านยาก"""
    crop = f"crop={CORNER_PX}:{CORNER_PX}:{CORNER_MARGIN}:{CORNER_MARGIN}"
    vf = f"fps=1,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,{crop},format=gray"
    try:
        raw = _run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", vf, "-frames:v", str(samples), "-f", "rawvideo", "-"])
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        return None
    size = CORNER_PX * CORNER_PX
    if len(raw) < size:
        return None
    a = np.frombuffer(raw[: len(raw) // size * size], np.uint8).reshape(-1, CORNER_PX, CORNER_PX).astype(np.float64)
    return float(np.abs(np.diff(a, axis=2)).mean())
