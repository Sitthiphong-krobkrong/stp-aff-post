"""handoff — สร้าง docs/HANDOFF.md สรุปสถานะสำหรับ Claude session ใหม่ (pipeline.py handoff)

ส่วน AUTO สร้างจาก script ล้วน (deterministic ไม่เรียก AI): status, queue, git, run-log
ส่วน MANUAL (ระหว่าง marker) ให้ Claude session ที่กำลังจะจบเติมเอง และจะถูกเก็บไว้เมื่อรันซ้ำ
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Bangkok")
ROOT = Path(__file__).resolve().parent.parent
HANDOFF_MD = ROOT / "docs" / "HANDOFF.md"
RUN_LOG = ROOT / "output" / "logs" / "run_log.jsonl"
M_START = "<!-- MANUAL:START -->"
M_END = "<!-- MANUAL:END -->"
MANUAL_TEMPLATE = (
    "### งานที่ทำค้างอยู่ (work in progress)\n- (ยังไม่ได้กรอก)\n\n"
    "### STP ตัดสินใจแล้วแต่ยังไม่อยู่ใน rules/\n- (ยังไม่ได้กรอก)\n\n"
    "### คำถามที่ยังรอ STP\n- (ไม่มี)\n"
)
MAX_SECTION_LINES = 8
MAX_BYTES = 8 * 1024  # ทุก session อ่านไฟล์นี้ ต้องสั้น ของเก่าดูจาก git history


def _run(args: list[str], cwd: Path = ROOT, timeout: int = 60) -> str:
    """รันคำสั่ง read-only; ล้มเหลวคืนข้อความสั้น ๆ แทน exception"""
    try:
        p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return f"(unavailable: {exc.__class__.__name__})"
    out = (p.stdout or "").rstrip()
    if p.returncode != 0 and not out:
        return f"(exit {p.returncode}: {(p.stderr or '').strip()[:200]})"
    return out


def _clip(text: str, limit: int = MAX_SECTION_LINES) -> str:
    lines = text.splitlines()
    if len(lines) > limit:
        lines = lines[:limit] + [f"... (+{len(lines) - limit} lines, run the command for full output)"]
    return "\n".join(lines)


def tail_run_log(path: Path | None = None, n: int = 8) -> list[str]:
    path = path or RUN_LOG
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[-n:]:
        try:
            r = json.loads(line)
            flag = "FAIL" if r.get("status") else "ok"
            out.append(f"{r.get('ts', '?')} {r.get('command', '?')} {flag} {r.get('duration_s', '?')}s")
        except ValueError:
            continue
    return out


def extract_manual(existing: str) -> str:
    """ดึงส่วน MANUAL เดิมเพื่อไม่ให้หายตอน regenerate"""
    m = re.search(re.escape(M_START) + r"\n(.*?)\n?" + re.escape(M_END), existing, re.DOTALL)
    return m.group(1).strip("\n") + "\n" if m else MANUAL_TEMPLATE


def build(manual: str | None = None, now: datetime | None = None) -> str:
    now = now or datetime.now(TZ)
    py = sys.executable
    status = _run([py, "scripts/pipeline.py", "status"])
    branch = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"])
    head = _run(["git", "log", "--oneline", "-3"])
    dirty = _run(["git", "status", "--porcelain"])
    ahead = _run(["git", "log", "--oneline", "@{u}..HEAD"])
    return "\n".join([
        "# HANDOFF — สถานะล่าสุดสำหรับ session ใหม่",
        "",
        f"> generated {now.isoformat(timespec='minutes')} โดย `python3 scripts/pipeline.py handoff`",
        "> session ใหม่: อ่านไฟล์นี้ก่อน แล้วค่อยอ่าน `rules/core.md` + ไฟล์ stage ที่จะทำ",
        "",
        "## AUTO (จาก script)",
        "",
        f"### Git\n- branch: `{branch}`",
        "- uncommitted:" + (("\n```\n" + _clip(dirty, 10) + "\n```") if dirty else " (clean)"),
        "- unpushed:" + (("\n```\n" + _clip(ahead, 5) + "\n```") if ahead and not ahead.startswith("(") else " (none/unknown)"),
        "- recent commits:\n```\n" + head + "\n```",
        "",
        "### Pipeline status\n```\n" + _clip(status) + "\n```",
        "",
        "> queue/run-log: รัน `pipeline.py queue` / `pipeline.py run-log` เอง (ไม่ใส่ที่นี่เพื่อลด token)",
        "",
        "## MANUAL (Claude session ที่ปิดงานเป็นคนกรอก)",
        "",
        M_START,
        (manual if manual is not None else MANUAL_TEMPLATE).rstrip("\n"),
        M_END,
        "",
    ])


def run(commit: bool = False, path: Path | None = None) -> int:
    path = path or HANDOFF_MD
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    manual = extract_manual(existing) if existing else None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build(manual), encoding="utf-8")
    size = path.stat().st_size
    print(f"wrote {path} ({size} bytes)")
    if size > MAX_BYTES:
        print(f"WARNING: HANDOFF เกิน {MAX_BYTES} bytes ให้ตัดส่วน MANUAL เหลือเฉพาะสถานะปัจจุบัน + งานค้าง")
    print("ต่อไป: เติมส่วน MANUAL (งานค้าง / การตัดสินใจของ STP ที่ยังไม่อยู่ใน rules/) แล้วรัน handoff --commit")
    if commit:
        rel = str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)
        # commit เฉพาะไฟล์นี้ ไม่แตะไฟล์อื่นที่ session อื่นกำลังแก้; ไม่ push
        _run(["git", "add", "--", rel])
        msg = _run(["git", "commit", "-m", "docs: update session handoff", "--only", "--", rel])
        print(msg.splitlines()[0] if msg else "commit: nothing")
        print("ยังไม่ push -- ให้ STP สั่ง git push เอง")
    return 0
