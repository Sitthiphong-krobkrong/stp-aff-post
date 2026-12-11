"""usage_log — บันทึกเวลา + token ต่อ step ของ POC e2e (อ่าน usage จริงจาก transcript ของ Claude Code)

ใช้:
    python3 scripts/usage_log.py begin NAME --who claude --tool "gen_images" [--poc output/poc/xxx]
    python3 scripts/usage_log.py end NAME [--codex-calls 4] [--stp-min 2] [--flow-credits 0] [--note ...]
    python3 scripts/usage_log.py add NAME --start ISO --end ISO --who ... --tool ...   # backfill
    python3 scripts/usage_log.py report [--poc ...]    # เขียน poc-log.json + poc-log.md

token รวมจาก message.usage ของ assistant message ใน transcript ที่ timestamp อยู่ในช่วง start..end
(dedupe ด้วย message id; ถ้ามี id ซ้ำใช้ record สุดท้าย) ไม่ใช้ค่าประมาณ
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POC_ROOT = ROOT / "output" / "poc"


def _default_poc() -> Path:
    """โฟลเดอร์ run ล่าสุด (run1, run2, ...) ที่เรียงตามเลข; ยังไม่มี = run1"""
    runs = sorted((p for p in POC_ROOT.glob("run[0-9]*") if p.is_dir()),
                  key=lambda p: int("".join(ch for ch in p.name.split("-")[0] if ch.isdigit()) or 0))
    return runs[-1] if runs else POC_ROOT / "run1"
PROJECTS = Path.home() / ".claude" / "projects"
TOKEN_KEYS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def find_transcript(explicit: str | None) -> Path | None:
    if explicit:
        return Path(explicit).expanduser()
    folder = PROJECTS / str(ROOT).replace("/", "-")
    files = sorted(folder.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0] if files else None


def load_usage(transcript: Path) -> list[tuple[datetime, dict]]:
    """[(timestamp, usage)] ต่อ message id (ตัวสุดท้ายของ id นั้น)"""
    by_id: dict[str, tuple[datetime, dict]] = {}
    for line in transcript.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if d.get("type") != "assistant":
            continue
        msg = d.get("message") or {}
        usage = msg.get("usage")
        if not usage or not d.get("timestamp"):
            continue
        by_id[msg.get("id") or d.get("uuid")] = (_parse(d["timestamp"]), usage)
    return list(by_id.values())


def sum_tokens(rows: list[tuple[datetime, dict]], start: datetime, end: datetime) -> dict:
    total = dict.fromkeys(TOKEN_KEYS, 0)
    calls = 0
    for ts, usage in rows:
        if start <= ts <= end:
            calls += 1
            for k in TOKEN_KEYS:
                total[k] += int(usage.get(k) or 0)
    total["model_calls"] = calls
    return total


def _paths(poc: str | None) -> tuple[Path, Path]:
    base = Path(poc) if poc else _default_poc()
    base.mkdir(parents=True, exist_ok=True)
    return base / "poc-log.json", base / "poc-log.md"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"steps": []}


def _save(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _fmt_s(sec: float) -> str:
    m, s = divmod(int(sec), 60)
    return f"{m}m{s:02d}s"


def render_md(data: dict) -> str:
    lines = ["# POC log", "",
             "| step | who | tool | wall | calls | in | out | cache_w | cache_r | codex | STP min | Flow cr |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    tot = dict.fromkeys(TOKEN_KEYS, 0)
    tot.update(model_calls=0, wall=0.0, codex=0, stp=0.0, flow=0)
    for s in data["steps"]:
        t = s.get("tokens", {})
        wall = s.get("wall_s", 0)
        lines.append(f"| {s['name']} | {s.get('who','')} | {s.get('tool','')} | {_fmt_s(wall)} | {t.get('model_calls',0)} | "
                     f"{t.get('input_tokens',0)} | {t.get('output_tokens',0)} | {t.get('cache_creation_input_tokens',0)} | "
                     f"{t.get('cache_read_input_tokens',0)} | {s.get('codex_calls',0)} | {s.get('stp_min',0)} | {s.get('flow_credits',0)} |")
        for k in TOKEN_KEYS:
            tot[k] += t.get(k, 0)
        tot["model_calls"] += t.get("model_calls", 0)
        tot["wall"] += wall
        tot["codex"] += s.get("codex_calls", 0)
        tot["stp"] += s.get("stp_min", 0)
        tot["flow"] += s.get("flow_credits", 0)
    lines.append(f"| **total** | | | {_fmt_s(tot['wall'])} | {tot['model_calls']} | {tot['input_tokens']} | {tot['output_tokens']} | "
                 f"{tot['cache_creation_input_tokens']} | {tot['cache_read_input_tokens']} | {tot['codex']} | {tot['stp']} | {tot['flow']} |")
    lines += ["", "token: อ่านจาก transcript จริง (cache_w/cache_r = cache write/read); wall = end - start ของ step"]
    return "\n".join(lines) + "\n"


def report(poc: str | None, transcript_arg: str | None) -> int:
    jpath, mpath = _paths(poc)
    data = _load(jpath)
    tr = find_transcript(transcript_arg)
    rows = load_usage(tr) if tr else []
    for s in data["steps"]:
        if not s.get("end"):
            continue
        start, end = _parse(s["start"]), _parse(s["end"])
        s["wall_s"] = (end - start).total_seconds()
        s["tokens"] = sum_tokens(rows, start, end)
    data["transcript"] = str(tr) if tr else None
    _save(jpath, data)
    mpath.write_text(render_md(data), encoding="utf-8")
    print(mpath.read_text(encoding="utf-8"))
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["begin", "end", "add", "report"])
    p.add_argument("name", nargs="?")
    p.add_argument("--poc")
    p.add_argument("--transcript")
    p.add_argument("--who", default="claude")
    p.add_argument("--tool", default="")
    p.add_argument("--start")
    p.add_argument("--end")
    p.add_argument("--codex-calls", type=int, default=0)
    p.add_argument("--stp-min", type=float, default=0)
    p.add_argument("--flow-credits", type=int, default=0)
    p.add_argument("--note", default="")
    a = p.parse_args()

    if a.cmd == "report":
        return report(a.poc, a.transcript)
    if not a.name:
        p.error("ต้องระบุ NAME")
    jpath, _ = _paths(a.poc)
    data = _load(jpath)
    steps = data["steps"]
    if a.cmd == "begin":
        steps.append({"name": a.name, "who": a.who, "tool": a.tool, "start": a.start or _now(), "end": None})
    elif a.cmd == "add":
        if not (a.start and a.end):
            p.error("add ต้องมี --start และ --end")
        steps.append({"name": a.name, "who": a.who, "tool": a.tool, "start": a.start, "end": a.end,
                      "codex_calls": a.codex_calls, "stp_min": a.stp_min, "flow_credits": a.flow_credits, "note": a.note})
    else:
        open_steps = [s for s in steps if s["name"] == a.name and not s.get("end")]
        if not open_steps:
            print(f"ไม่พบ step ที่เปิดอยู่: {a.name}", file=sys.stderr)
            return 1
        s = open_steps[-1]
        s.update(end=a.end or _now(), codex_calls=a.codex_calls, stp_min=a.stp_min,
                 flow_credits=a.flow_credits, note=a.note)
    _save(jpath, data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
