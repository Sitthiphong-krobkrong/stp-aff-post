"""usage_stats — สรุป token + เวลา ต่อวัน/สัปดาห์/stage (pipeline.py stats)

แหล่งข้อมูล (แยก measured / estimated ชัดเจน):
- MEASURED  Claude Code session: อ่านจาก ~/.claude/projects/<repo>/*.jsonl (message.usage ต่อ assistant message,
            dedup ด้วย message.id+requestId) -> input/output/cache tokens จริง
- MEASURED  เวลา script/codex: output/logs/run_log.jsonl (wall time จริง; token ของ codex ถ้า parse ได้)
- ESTIMATED เวลา Claude "active" = รวมช่วงห่างระหว่าง message ที่ <= IDLE_GAP_S (ไม่นับช่วงที่ STP ไม่ได้อยู่หน้าจอ)
            -> ประมาณการ ไม่ใช่ wall time ที่ Claude ทำงานจริง
- Claude session ไม่มี stage ในตัว (ไฟล์ session ไม่บอกว่าทำ caption/QA) -> แสดงแยกตามวัน/สัปดาห์/session เท่านั้น
ผลสรุปถูก upsert ลง data/usage_log.jsonl (1 บรรทัดต่อ source+session/stage+วัน; รันซ้ำได้ ไม่ซ้อน)
ไม่เก็บ prompt/ข้อความ/path ส่วนตัว: เก็บเฉพาะ session id, วัน, ตัวเลข
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Bangkok")
ROOT = Path(__file__).resolve().parent.parent
USAGE_LOG = ROOT / "data" / "usage_log.jsonl"
RUN_LOG = ROOT / "output" / "logs" / "run_log.jsonl"
CLAUDE_PROJECTS = Path.home() / ".claude" / "projects"
IDLE_GAP_S = 300
REPO_HINT = "stp-aff-post"
TOKEN_KEYS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")

# command ใน run_log -> stage
_STAGES = (
    ("prepare", ("shortlist", "prepare", "video-pick", "check-candidate", "import-reports", "offer-verify", "lint-caption", "render-brief")),
    ("gen", ("gen_images",)),
    ("qa", ("qa", "assemble")),
    ("schedule", ("fb_post", "schedule_batch", "schedule-batch", "mark-scheduled", "mark-published", "check-ready")),
)


def stage_of(command: str) -> str:
    parts = command.split()
    tool, sub = (parts + ["", ""])[:2]
    for stage, names in _STAGES:
        if tool in names or sub in names:
            return stage
    return "other"


def _day(ts: datetime) -> str:
    return ts.astimezone(TZ).date().isoformat()


def week_of(day: str) -> str:
    """ISO week label, e.g. 2026-W50"""
    y, w, _ = date.fromisoformat(day).isocalendar()
    return f"{y}-W{w:02d}"


def read_claude_sessions(projects_dir: Path | None = None, repo_hint: str = REPO_HINT) -> list[dict]:
    """คืน rows ต่อ (session, day): tokens จริง + active_s (ประมาณ)"""
    projects_dir = projects_dir or CLAUDE_PROJECTS
    if not projects_dir.exists():
        return []
    seen: set[tuple[str, str]] = set()
    acc: dict[tuple[str, str], dict] = {}
    for d in sorted(projects_dir.iterdir()):
        if not d.is_dir() or repo_hint not in d.name:
            continue
        for f in sorted(d.glob("*.jsonl")):
            stamps: list[tuple[datetime, str]] = []
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    e = json.loads(line)
                    ts = datetime.fromisoformat(str(e["timestamp"]).replace("Z", "+00:00"))
                except (ValueError, KeyError, TypeError):
                    continue
                sid = str(e.get("sessionId") or f.stem)
                stamps.append((ts, sid))
                msg = e.get("message") if isinstance(e.get("message"), dict) else None
                usage = msg.get("usage") if msg else None
                if e.get("type") != "assistant" or not isinstance(usage, dict):
                    continue
                key = (str(msg.get("id", "")), str(e.get("requestId", "")))
                if key != ("", ""):
                    if key in seen:
                        continue
                    seen.add(key)
                row = acc.setdefault((sid, _day(ts)), _blank_claude(sid, _day(ts)))
                row["messages"] += 1
                for k in TOKEN_KEYS:
                    row[k] += int(usage.get(k) or 0)
            stamps.sort()
            for (a, _), (b, sid) in zip(stamps, stamps[1:]):
                gap = (b - a).total_seconds()
                if 0 < gap <= IDLE_GAP_S:
                    row = acc.setdefault((sid, _day(b)), _blank_claude(sid, _day(b)))
                    row["active_s_est"] += gap
    rows = list(acc.values())
    for r in rows:
        r["active_s_est"] = round(r["active_s_est"])
    return sorted(rows, key=lambda r: (r["day"], r["session"]))


def _blank_claude(sid: str, day: str) -> dict:
    return {"source": "claude_session", "session": sid, "day": day, "messages": 0, "active_s_est": 0.0,
            **{k: 0 for k in TOKEN_KEYS}}


def read_run_log(path: Path | None = None) -> list[dict]:
    """รวม run_log เป็น rows ต่อ (stage, day); wall time + codex token = measured"""
    path = path or RUN_LOG
    if not path.exists():
        return []
    acc: dict[tuple[str, str], dict] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
            day = _day(datetime.fromisoformat(r["ts"]))
        except (ValueError, KeyError):
            continue
        stage = stage_of(r.get("command", ""))
        row = acc.setdefault((stage, day), {"source": "script", "stage": stage, "day": day, "runs": 0,
                                            "failed": 0, "wall_s": 0.0, "tokens": 0, "tokens_unknown_runs": 0})
        row["runs"] += 1
        row["failed"] += 1 if r.get("status") else 0
        row["wall_s"] += float(r.get("duration_s") or 0)
        if r.get("tokens") is None:
            row["tokens_unknown_runs"] += 1
        else:
            row["tokens"] += int(r["tokens"])
    for r in acc.values():
        r["wall_s"] = round(r["wall_s"], 1)
    return sorted(acc.values(), key=lambda r: (r["day"], r["stage"]))


def _row_key(r: dict) -> tuple:
    return (r["source"], r.get("session") or r.get("stage"), r["day"])


def upsert_log(rows: list[dict], path: Path | None = None) -> int:
    """เขียน rows ลง usage_log.jsonl แบบ idempotent; ไม่ลบ row เก่าที่ source หาย (เช่น session ถูกลบจาก ~/.claude)"""
    path = path or USAGE_LOG
    existing: dict[tuple, dict] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                existing[_row_key(r)] = r
            except (ValueError, KeyError):
                continue
    for r in rows:
        existing[_row_key(r)] = r
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(existing.values(), key=lambda r: (r["day"], r["source"], str(_row_key(r)[1])))
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in ordered), encoding="utf-8")
    return len(ordered)


def load_log(path: Path | None = None) -> list[dict]:
    path = path or USAGE_LOG
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def summarize(rows: list[dict], by: str = "day", days: int = 14, today: date | None = None) -> list[dict]:
    """รวมต่อ day หรือ week; คืน list เรียงเก่า->ใหม่"""
    today = today or datetime.now(TZ).date()
    since = (today - timedelta(days=days - 1)).isoformat()
    buckets: dict[str, dict] = defaultdict(lambda: {"claude_tokens": 0, "claude_out": 0, "claude_active_s_est": 0,
                                                    "claude_sessions": set(), "script_wall_s": 0.0, "script_runs": 0,
                                                    "codex_tokens": 0, "codex_unknown_runs": 0,
                                                    "stages": defaultdict(float)})
    for r in rows:
        if r["day"] < since:
            continue
        b = buckets[r["day"] if by == "day" else week_of(r["day"])]
        if r["source"] == "claude_session":
            b["claude_tokens"] += sum(r.get(k, 0) for k in TOKEN_KEYS)
            b["claude_out"] += r.get("output_tokens", 0)
            b["claude_active_s_est"] += r.get("active_s_est", 0)
            b["claude_sessions"].add(r["session"])
        else:
            b["script_wall_s"] += r.get("wall_s", 0)
            b["script_runs"] += r.get("runs", 0)
            b["codex_tokens"] += r.get("tokens", 0)
            b["codex_unknown_runs"] += r.get("tokens_unknown_runs", 0)
            b["stages"][r["stage"]] += r.get("wall_s", 0)
    out = []
    for k in sorted(buckets):
        b = buckets[k]
        out.append({"period": k, **{x: b[x] for x in b if x not in ("claude_sessions", "stages")},
                    "claude_sessions": len(b["claude_sessions"]),
                    "stages": {s: round(v, 1) for s, v in sorted(b["stages"].items())}})
    return out


def _fmt_s(s: float) -> str:
    s = int(s)
    return f"{s // 3600}h{s % 3600 // 60:02d}m" if s >= 3600 else f"{s // 60}m{s % 60:02d}s"


def render(summary: list[dict], by: str) -> str:
    lines = [f"{'period':<10} {'sess':>4} {'claude tok':>12} {'out tok':>9} {'active~':>8} | {'script':>8} {'runs':>4} {'codex tok':>10}  stages(wall)"]
    for r in summary:
        st = " ".join(f"{k}={_fmt_s(v)}" for k, v in r["stages"].items())
        unk = f" (+{r['codex_unknown_runs']} run token=?)" if r["codex_unknown_runs"] else ""
        lines.append(f"{r['period']:<10} {r['claude_sessions']:>4} {r['claude_tokens']:>12,} {r['claude_out']:>9,} "
                     f"{_fmt_s(r['claude_active_s_est']):>8} | {_fmt_s(r['script_wall_s']):>8} {r['script_runs']:>4} "
                     f"{r['codex_tokens']:>10,}  {st}{unk}")
    lines += ["",
              "MEASURED: claude tok (input+output+cache จาก session JSONL), script wall, codex tok (เฉพาะรอบที่ parse ได้)",
              "ESTIMATED: active~ = รวมช่วงห่างระหว่าง message <= 5 นาที (ไม่ใช่ wall time ของ Claude)",
              "ไม่มี stage ราย Claude session; stage มีเฉพาะ script/codex"]
    return "\n".join(lines)


def run(by: str = "day", days: int = 14, projects_dir: Path | None = None, run_log: Path | None = None,
        log_path: Path | None = None) -> str:
    rows = read_claude_sessions(projects_dir) + read_run_log(run_log)
    upsert_log(rows, log_path)
    return render(summarize(load_log(log_path), by=by, days=days), by)
