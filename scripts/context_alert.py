"""context_alert — Claude Code hook (UserPromptSubmit) เตือนเมื่อ context ของ session ใหญ่เกิน threshold

อ่านเฉพาะท้าย transcript JSONL (ถูกและเร็ว) หา assistant message ล่าสุดที่มี usage
context ~= input + cache_creation + cache_read ของ message นั้น
ไม่ block prompt เสมอ (exit 0); error ใด ๆ = เงียบ
ตั้ง threshold: env STP_CONTEXT_ALERT_TOKENS (default 150000)
เตือนซ้ำเมื่อ context โตเพิ่มอีก REWARN_STEP เท่านั้น (กันเตือนทุก prompt)
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

DEFAULT_THRESHOLD = 150_000
REWARN_STEP = 50_000
TAIL_BYTES = 512 * 1024


def context_tokens(transcript: Path, tail_bytes: int = TAIL_BYTES) -> int | None:
    """context tokens ของ assistant message ล่าสุด; None ถ้าอ่านไม่ได้"""
    try:
        size = transcript.stat().st_size
        with transcript.open("rb") as f:
            f.seek(max(0, size - tail_bytes))
            data = f.read().decode("utf-8", errors="replace")
    except OSError:
        return None
    for line in reversed(data.splitlines()):
        try:
            e = json.loads(line)
        except ValueError:
            continue  # บรรทัดแรกของ tail อาจถูกตัดกลาง
        msg = e.get("message") if isinstance(e, dict) else None
        usage = msg.get("usage") if isinstance(msg, dict) else None
        if e.get("type") == "assistant" and isinstance(usage, dict):
            return sum(int(usage.get(k) or 0) for k in
                       ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return None


def threshold() -> int:
    try:
        return int(os.environ.get("STP_CONTEXT_ALERT_TOKENS", DEFAULT_THRESHOLD))
    except ValueError:
        return DEFAULT_THRESHOLD


def should_warn(tokens: int, session_id: str, state_dir: Path | None = None) -> bool:
    limit = threshold()
    if tokens < limit:
        return False
    state = (state_dir or Path(tempfile.gettempdir())) / f"stp-ctx-alert-{session_id or 'x'}.txt"
    try:
        last = int(state.read_text()) if state.exists() else 0
    except (OSError, ValueError):
        last = 0
    if last and tokens < last + REWARN_STEP:
        return False
    try:
        state.write_text(str(tokens))
    except OSError:
        pass
    return True


def message(tokens: int) -> str:
    return (f"Context ของ session นี้ ~{tokens // 1000}k tokens (เกิน {threshold() // 1000}k): "
            "ทุก prompt ต้องอ่าน cache ทั้งก้อน ทำให้เปลือง token — "
            "รัน `python3 scripts/pipeline.py handoff` เติมส่วน MANUAL ใน docs/HANDOFF.md "
            "แล้วแนะนำ STP เปิด session ใหม่ (ให้อ่าน docs/HANDOFF.md ก่อน)")


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        tp = payload.get("transcript_path")
        if not tp:
            return 0
        tokens = context_tokens(Path(tp))
        if tokens is None or not should_warn(tokens, str(payload.get("session_id", ""))):
            return 0
        text = message(tokens)
        print(json.dumps({
            "systemMessage": text,
            "hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text},
        }, ensure_ascii=False))
    except Exception:  # noqa: BLE001 - hook ต้องไม่ทำให้ prompt พัง
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
