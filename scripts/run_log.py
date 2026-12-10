"""
run_log — บันทึกเวลา + token ของทุกรอบที่รัน (output/logs/run_log.jsonl, 1 บรรทัด/รอบ)

- script Python ล้วน: tokens = 0
- codex exec (gen_images --run): อ่านจากบรรทัด "tokens used" ใน stderr ของ codex; ถ้าไม่เจอ = null (unknown)
- Claude Code session (caption/brief/QA ที่ AI ทำ) ไม่ผ่าน script นี้ → ดูจาก /usage ของ Claude แทน
ห้ามเก็บ argv ที่อาจมี secret: เก็บแค่ชื่อ command + flag (ไม่เก็บค่า)
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Bangkok")
LOG_PATH = Path("output/logs/run_log.jsonl")
_TOKENS_RE = re.compile(r"tokens used[:\s]*([\d,]+)", re.IGNORECASE)

# ตัวนับ token ของ AI step ในรอบนี้ (None = ไม่รู้)
_tokens: dict[str, int | None] = {"value": 0}


def parse_codex_tokens(text: str) -> int | None:
    m = _TOKENS_RE.findall(text or "")
    return int(m[-1].replace(",", "")) if m else None


def add_tokens(n: int | None) -> None:
    """รวม token ของ AI call; ถ้ามีครั้งไหน unknown ทั้งรอบเป็น unknown"""
    if n is None or _tokens["value"] is None:
        _tokens["value"] = None
    else:
        _tokens["value"] += n


def _safe_args(argv: list[str]) -> str:
    """เก็บ subcommand + ชื่อ flag เท่านั้น — ไม่เก็บค่า (กัน path/secret หลุดลง log)"""
    keep = [a.split("=", 1)[0] for a in argv if a.startswith("-") and not re.fullmatch(r"-[\d.]+", a)]
    head = argv[0] if argv and not argv[0].startswith("-") else ""
    return " ".join([head] + keep).strip()


def record(command: str, duration_s: float, status: int, tokens: int | None, path: Path | None = None) -> dict:
    path = path or LOG_PATH
    entry = {
        "ts": datetime.now(TZ).isoformat(timespec="seconds"),
        "command": command,
        "duration_s": round(duration_s, 2),
        "status": status,
        "tokens": tokens,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def run_logged(tool: str, fn) -> None:
    """เรียก main() แล้วบันทึกเวลา/สถานะ/token; ส่ง exit code เดิมต่อ"""
    if os.environ.get("STP_RUN_LOG") == "0":  # tests ที่ spawn subprocess ไม่ให้ปน log จริง
        fn()
        return
    _tokens["value"] = 0
    t0 = time.monotonic()
    code: int = 0
    try:
        fn()
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        raise
    except BaseException:
        code = 1
        raise
    finally:
        try:
            record(f"{tool} {_safe_args(sys.argv[1:])}".strip(), time.monotonic() - t0, code, _tokens["value"])
        except OSError:
            pass


def summarize(days: int = 7, path: Path | None = None, now: datetime | None = None) -> dict:
    path = path or LOG_PATH
    now = now or datetime.now(TZ)
    since = now - timedelta(days=days)
    rows = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if datetime.fromisoformat(r["ts"]) >= since:
                rows.append(r)
    by_cmd: dict[str, dict] = {}
    for r in rows:
        c = by_cmd.setdefault(r["command"], {"runs": 0, "failed": 0, "total_s": 0.0, "tokens": 0, "tokens_unknown": 0})
        c["runs"] += 1
        c["failed"] += 1 if r["status"] else 0
        c["total_s"] = round(c["total_s"] + r["duration_s"], 2)
        if r["tokens"] is None:
            c["tokens_unknown"] += 1
        else:
            c["tokens"] += r["tokens"]
    for c in by_cmd.values():
        c["avg_s"] = round(c["total_s"] / c["runs"], 2)
    return {
        "days": days,
        "runs": len(rows),
        "total_s": round(sum(r["duration_s"] for r in rows), 2),
        "tokens": sum(r["tokens"] or 0 for r in rows),
        "tokens_unknown_runs": sum(1 for r in rows if r["tokens"] is None),
        "by_command": dict(sorted(by_cmd.items(), key=lambda kv: -kv[1]["total_s"])),
        "note": "นับเฉพาะ script ใน repo; token ของ Claude Code session ไม่อยู่ในนี้",
    }
