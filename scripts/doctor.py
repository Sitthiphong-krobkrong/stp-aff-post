"""
doctor — เช็คสุขภาพ pipeline ในคำสั่งเดียว + validate คิวทั้งก้อนก่อนตั้งเวลา (read-only, 0 AI tokens)

    python3 scripts/pipeline.py doctor [--days 4] [--json]
    python3 scripts/pipeline.py validate-queue [--json]

doctor = env/token (แสดงแค่ว่ามี/ไม่มี ไม่พิมพ์ค่า) + cookie age + launchd + horizon ของคิว + pack ที่ค้าง + validate-queue
validate-queue = ตรวจกฎทั้งคิว (ready-to-post + scheduled) รอบเดียว โดย reuse ตัวตรวจเดิม (sub_id_problem, type_key, parse_variant)
Exit code: 1 ถ้ามี FAIL (WARN ไม่ทำให้ fail)
"""

from __future__ import annotations

import json
import re
import stat
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.ab_variant import parse_variant
from scripts.product_type import type_key
from scripts.sub_id import sub_id_problem

TZ = ZoneInfo("Asia/Bangkok")
POST_TIMES = ("12:00", "21:00")  # image posts สูงสุด 2/วัน (Reels 22:00 แยก)
ALLOWED_TIMES = ("12:00", "19:30", "21:00")  # 19:30 แทน slot เย็น 21:00 ได้
EVENING_ALIASES = {"21:00": ("21:00", "19:30")}
REPOST_DAYS = 14
COOKIE_WARN_DAYS = 5
HEARTBEAT_MAX_HOURS = 26
HEARTBEAT_JOBS = ("check-ready", "mark-published")
SECRET_FILES = (".env", ".shopee_session.json")
REQUIRED_ENV = ("FB_PAGE_ID", "FB_PAGE_TOKEN")
_PKG_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})_(\d{2})(\d{2})-")

OK, WARN, FAIL = "OK", "WARN", "FAIL"


@dataclass
class Finding:
    level: str
    area: str
    msg: str


def _json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _norm_caption(text: str) -> str:
    """เทียบ caption โดยตัดบรรทัดพิกัด — กติกาเดียวกับ fb_post._norm_caption"""
    lines = [l.strip() for l in (text or "").splitlines() if l.strip() and not l.strip().startswith("พิกัด")]
    return "\n".join(lines)


def _caption_of(pkg: Path, post: dict) -> str:
    if post.get("caption"):
        return str(post["caption"])
    try:
        return (pkg / "caption.txt").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


@dataclass
class _Pack:
    path: Path
    stage: str  # ready | scheduled | published
    day: date
    hhmm: str
    product: dict
    post: dict

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def item_id(self) -> str:
        return str(self.product.get("item_id") or self.post.get("item_id") or "")


def _load_packs(root: Path) -> tuple[list[_Pack], list[Finding]]:
    packs: list[_Pack] = []
    bad: list[Finding] = []
    for stage, sub in (("ready", "ready-to-post"), ("scheduled", "scheduled"), ("published", "published")):
        base = root / "output" / sub
        for d in sorted(base.iterdir()) if base.is_dir() else []:
            if not d.is_dir() or d.name.startswith("."):
                continue
            m = _PKG_RE.match(d.name)
            if not m:
                if stage != "published":
                    bad.append(Finding(FAIL, "queue", f"{d.name}: ชื่อไม่ใช่ YYYY-MM-DD_HHMM-* ({stage})"))
                continue
            try:
                day = date.fromisoformat(m.group(1))
            except ValueError:
                bad.append(Finding(FAIL, "queue", f"{d.name}: วันที่ในชื่อไม่ถูกต้อง"))
                continue
            packs.append(_Pack(d, stage, day, f"{m.group(2)}:{m.group(3)}", _json(d / "product.json"), _json(d / "post.json")))
    return packs, bad


def validate_queue(root: Path = Path("."), today: date | None = None) -> list[Finding]:
    """ตรวจกฎทั้งคิว (ready + scheduled) — คืนเฉพาะ FAIL/WARN; ว่าง = ผ่านหมด

    กฎ: เวลา 12:00/21:00, <=2 image posts/วัน, Sub ID ต้องมี item ID ตรง pack, caption มี affiliate link,
    ห้าม item ซ้ำ/caption ซ้ำใน 14 วัน (รวม published), ห้าม product_type ซ้ำในคิว, A/B อย่างละ 1 ต่อวัน
    """
    today = today or datetime.now(TZ).date()
    packs, out = _load_packs(root)
    queue = [p for p in packs if p.stage in ("ready", "scheduled")]
    # วันที่ผ่านไปแล้วและยังค้างใน queue = ลืม mark-published (ไม่ใช่ปัญหาของกฎโพสต์) -> WARN แยก
    for p in queue:
        if p.day < today:
            out.append(Finding(WARN, "queue", f"{p.name}: เลยวันโพสต์แล้วแต่ยังอยู่ใน {p.stage} (mark-published?)"))
    active = [p for p in queue if p.day >= today]

    for p in active:
        if p.hhmm not in ALLOWED_TIMES:
            out.append(Finding(FAIL, "queue", f"{p.name}: เวลา {p.hhmm} ต้องเป็น {'/'.join(ALLOWED_TIMES)}"))
        if not p.item_id:
            out.append(Finding(FAIL, "queue", f"{p.name}: ไม่มี item_id"))
        elif p.product.get("item_id") and p.post.get("item_id") and str(p.post["item_id"]) != str(p.product["item_id"]):
            out.append(Finding(FAIL, "queue", f"{p.name}: item_id ใน product.json ไม่ตรง post.json"))
        problem = sub_id_problem(str(p.product.get("sub_id", "")), p.item_id)
        if problem:
            out.append(Finding(FAIL, "queue", f"{p.name}: Sub ID {problem}"))
        vsub = str(p.product.get("video_sub_id") or "")
        if vsub or (p.post.get("fb_scheduled") or {}).get("reel"):  # ช่อง Reels: ต้องมีลิงก์ -V ที่ item ID ตรง
            vproblem = sub_id_problem(vsub, p.item_id, video=True) if vsub else "ไม่มี video_sub_id"
            if vproblem:
                out.append(Finding(FAIL, "video", f"{p.name}: Reels Sub ID {vproblem}"))
            elif not p.product.get("video_affiliate_link"):
                out.append(Finding(FAIL, "video", f"{p.name}: มี video_sub_id แต่ไม่มี video_affiliate_link"))
        from scripts.reel_caption import reel_link_problem   # pack ที่ตั้งใจทำ Reel ต้องไม่ค้าง {LINK_V} / ลิงก์ -V ว่าง
        reel_problem = reel_link_problem(p.path, p.product)
        if reel_problem:
            out.append(Finding(FAIL, "video", f"{p.name}: {reel_problem}"))
        link = p.post.get("affiliate_link") or p.product.get("affiliate_link")
        if not link:
            out.append(Finding(FAIL, "queue", f"{p.name}: ไม่มี affiliate_link"))
        elif link not in _caption_of(p.path, p.post):
            out.append(Finding(FAIL, "queue", f"{p.name}: caption ไม่มี affiliate link (lint-caption --sync?)"))

    # ต่อวัน: จำนวน + A/B
    by_day: dict[date, list[_Pack]] = {}
    for p in active:
        by_day.setdefault(p.day, []).append(p)
    for d, ps in sorted(by_day.items()):
        if len(ps) > len(POST_TIMES):
            out.append(Finding(FAIL, "queue", f"{d}: มี image post {len(ps)} (สูงสุด {len(POST_TIMES)}): " + ", ".join(p.name for p in ps)))
        slots = [p.hhmm for p in ps]
        dup_slot = sorted({s for s in slots if slots.count(s) > 1})
        if dup_slot:
            out.append(Finding(FAIL, "queue", f"{d}: slot ซ้ำ {', '.join(dup_slot)}"))
        if len(ps) == 2:
            variants = [parse_variant(str(p.product.get("sub_id", ""))) for p in ps]
            if None in variants:
                out.append(Finding(WARN, "ab", f"{d}: Sub ID ไม่มี variant -A/-B (ข้ามการเช็ค A/B)"))
            elif sorted(variants) != ["A", "B"]:
                out.append(Finding(FAIL, "ab", f"{d}: ต้องมี A 1 + B 1 ต่อวัน (ได้ {variants[0]}/{variants[1]})"))

    # repost ใน 14 วัน: item ซ้ำ + caption ซ้ำ เทียบ queue กับ queue/published (pack ที่ active เท่านั้นเป็นฝั่งซ้าย)
    reported: set[frozenset] = set()
    for p in active:
        cap = _norm_caption(_caption_of(p.path, p.post))
        for o in packs:
            if o is p or abs((o.day - p.day).days) >= REPOST_DAYS:
                continue
            key = frozenset((p.name, o.name))
            if key in reported:
                continue
            if p.item_id and o.item_id == p.item_id:
                reported.add(key)
                out.append(Finding(FAIL, "repost", f"{p.name}: item เดียวกับ {o.name} ภายใน {REPOST_DAYS} วัน"))
            elif cap and _norm_caption(_caption_of(o.path, o.post)) == cap:
                reported.add(key)
                out.append(Finding(FAIL, "repost", f"{p.name}: caption ซ้ำกับ {o.name} ภายใน {REPOST_DAYS} วัน"))
    idx = root / "output" / "published_index.json"
    try:
        entries = json.loads(idx.read_text(encoding="utf-8")) if idx.exists() else []
    except (OSError, json.JSONDecodeError):
        entries = []
        out.append(Finding(WARN, "repost", "อ่าน published_index.json ไม่ได้ (ข้ามการเช็ค)"))
    for p in active:
        for e in entries if isinstance(entries, list) else []:
            try:
                pd = date.fromisoformat(str(e.get("posted_date")))
            except ValueError:
                continue
            if p.item_id and str(e.get("item_id")) == p.item_id and abs((pd - p.day).days) < REPOST_DAYS:
                out.append(Finding(FAIL, "repost", f"{p.name}: item เดียวกับที่โพสต์ {pd} (published_index)"))

    # product_type ซ้ำ: ในคิวเอง = FAIL, ซ้ำกับที่เคยโพสต์ (published_index) = WARN (pipeline.prepare กันไว้ตั้งแต่ตอนเลือก)
    seen: dict[str, _Pack] = {}
    for p in sorted(active, key=lambda x: (x.day, x.hhmm)):
        k = type_key(str(p.product.get("product_type", "")), str(p.product.get("name") or p.product.get("product_name") or ""))
        if not k:
            continue
        if k in seen:
            out.append(Finding(FAIL, "type", f"{p.name}: product_type '{k}' ซ้ำกับ {seen[k].name}"))
        else:
            seen[k] = p
    published_types = {type_key(str(e.get("product_type", ""))) for e in entries if isinstance(e, dict)} - {""}
    for k, p in seen.items():
        if k in published_types:
            out.append(Finding(WARN, "type", f"{p.name}: product_type '{k}' เคยโพสต์แล้ว (published_index)"))
    return out


# ---------------------------------------------------------------------------
# doctor
# ---------------------------------------------------------------------------

def _git_tracked(root: Path, name: str) -> bool:
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", name], cwd=root, capture_output=True, timeout=10, check=False)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def check_env(root: Path) -> list[Finding]:
    """แสดงแค่ 'มี/ไม่มี' ของ key — ห้ามพิมพ์ค่า token"""
    from scripts.fb_post import load_env
    out: list[Finding] = []
    env_path = root / ".env"
    env = load_env(env_path)
    missing = [k for k in REQUIRED_ENV if not env.get(k)]
    out.append(Finding(FAIL, "env", "ไม่พบ " + ", ".join(missing) + " (.env / env var / Keychain)") if missing
               else Finding(OK, "env", "FB_PAGE_ID + FB_PAGE_TOKEN พร้อม"))
    if env_path.exists() and env_path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        out.append(Finding(WARN, "env", ".env เปิดให้ group/other อ่านได้ — chmod 600 .env"))
    for name in SECRET_FILES:
        if (root / name).exists() and _git_tracked(root, name):
            out.append(Finding(FAIL, "env", f"{name} ถูก track ใน git (repo เป็น public!) — git rm --cached + rotate token"))
    return out


def check_cookie_age(root: Path, now: datetime | None = None) -> list[Finding]:
    f = root / ".shopee_session.json"
    if not f.exists():
        return [Finding(FAIL, "cookie", ".shopee_session.json ไม่มี — python3 scripts/chrome_cookies.py")]
    now = now or datetime.now(TZ)
    age = now - datetime.fromtimestamp(f.stat().st_mtime, TZ)
    if age > timedelta(days=COOKIE_WARN_DAYS):
        return [Finding(WARN, "cookie", f"cookie อายุ {age.days} วัน (> {COOKIE_WARN_DAYS}) — export ใหม่ / `pipeline.py check-ready --check-cookie` เช็คสดได้")]
    return [Finding(OK, "cookie", f"cookie อายุ {age.days} วัน (เช็คสดด้วย check-ready --check-cookie)")]


def _launchctl_labels() -> set[str] | None:
    try:
        r = subprocess.run(["launchctl", "list"], capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    return {line.split()[-1] for line in r.stdout.splitlines()[1:] if line.split()}


def check_launchd(root: Path, platform: str | None = None, labels_fn=_launchctl_labels,
                  now: datetime | None = None, agents_dir: Path | None = None) -> list[Finding]:
    expected = sorted(p.stem for p in (root / "ops" / "launchd").glob("*.plist"))
    out: list[Finding] = []
    if (platform or sys.platform) != "darwin":
        out.append(Finding(WARN, "launchd", f"ไม่ใช่ macOS — ข้ามเช็ค {len(expected)} job (รัน doctor บน Mac)"))
    else:
        loaded = labels_fn()
        agents = agents_dir or Path.home() / "Library" / "LaunchAgents"
        if loaded is None:
            out.append(Finding(WARN, "launchd", "อ่าน launchctl list ไม่ได้"))
        else:
            absent = [l for l in expected if l not in loaded]
            no_plist = [l for l in expected if not (agents / f"{l}.plist").exists()]
            if absent or no_plist:
                out.append(Finding(FAIL, "launchd", "job ไม่ได้ load: " + ", ".join(sorted(set(absent) | set(no_plist))) + " — bash scripts/install_launchd.sh"))
            else:
                out.append(Finding(OK, "launchd", f"{len(expected)} job load ครบ"))
    hb = _json(root / "output" / "logs" / "last_run.json")
    now = now or datetime.now(TZ)
    for job in HEARTBEAT_JOBS:
        ts = hb.get(job)
        if not ts:
            out.append(Finding(WARN, "launchd", f"{job}: ยังไม่เคยบันทึก heartbeat"))
            continue
        try:
            age = now - datetime.fromisoformat(ts)
        except ValueError:
            out.append(Finding(WARN, "launchd", f"{job}: heartbeat อ่านไม่ได้"))
            continue
        if age > timedelta(hours=HEARTBEAT_MAX_HOURS):
            out.append(Finding(FAIL, "launchd", f"{job}: ไม่รันมา {int(age.total_seconds() // 3600)} ชม. (last {ts})"))
        else:
            out.append(Finding(OK, "launchd", f"{job}: รันล่าสุด {ts}"))
    return out


def check_horizon(root: Path, days: int, today: date | None = None) -> list[Finding]:
    """ทุก slot (12:00/21:00) ของ N วันข้างหน้าต้องมี pack — วัน +1/+2 ขาด = FAIL, ไกลกว่านั้น = WARN"""
    today = today or datetime.now(TZ).date()
    names = [p.name for sub in ("ready-to-post", "scheduled") for p in ((root / "output" / sub).iterdir() if (root / "output" / sub).is_dir() else [])]
    out: list[Finding] = []
    for offset in range(1, days + 1):
        d = (today + timedelta(days=offset)).isoformat()
        for t in POST_TIMES:
            if not any(n.startswith(f"{d}_{a.replace(':', '')}-") for n in names for a in EVENING_ALIASES.get(t, (t,))):
                out.append(Finding(FAIL if offset <= 2 else WARN, "horizon", f"ไม่มี pack {d} {t}"))
    if not out:
        out.append(Finding(OK, "horizon", f"คิวครบ {days} วันข้างหน้า"))
    return out


def check_stuck(root: Path, today: date | None = None) -> list[Finding]:
    """pack ใน ready-to-post ที่ยังไม่ผ่าน gate ถึงขั้น QA — ใกล้วันโพสต์ (<=2 วัน) = FAIL ไม่งั้น WARN"""
    from scripts.pack_status import pack_report
    today = today or datetime.now(TZ).date()
    base = root / "output" / "ready-to-post"
    out: list[Finding] = []
    for d in sorted(base.glob("*/product.json")) if base.is_dir() else []:
        pkg = d.parent
        r = pack_report(pkg)
        if r["stage"] == "qa_overlay":
            continue
        m = _PKG_RE.match(pkg.name)
        left = (date.fromisoformat(m.group(1)) - today).days if m else 99
        out.append(Finding(FAIL if left <= 2 else WARN, "stuck",
                           f"{pkg.name}: ค้างที่ {r['stage']} [{r['owner']}] {r['what']} (อีก {left} วันโพสต์)"))
    if not out:
        out.append(Finding(OK, "stuck", "ไม่มี pack ค้างที่ gate"))
    return out


def run(root: Path = Path("."), days: int = 4, today: date | None = None, platform: str | None = None,
        labels_fn=_launchctl_labels) -> list[Finding]:
    root = Path(root)
    findings = check_env(root) + check_cookie_age(root) + check_launchd(root, platform, labels_fn) \
        + check_horizon(root, days, today) + check_stuck(root, today)
    q = validate_queue(root, today)
    findings += q or [Finding(OK, "queue", "คิวผ่านกฎทั้งหมด")]
    return findings


def render(findings: list[Finding]) -> str:
    icon = {OK: "[ OK ]", WARN: "[WARN]", FAIL: "[FAIL]"}
    lines = [f"{icon[f.level]} {f.area:<8} {f.msg}" for f in findings]
    n = {lv: sum(1 for f in findings if f.level == lv) for lv in (OK, WARN, FAIL)}
    lines.append(f"สรุป: {n[OK]} ok, {n[WARN]} warn, {n[FAIL]} fail")
    return "\n".join(lines)


def exit_code(findings: list[Finding]) -> int:
    return 1 if any(f.level == FAIL for f in findings) else 0


def main(argv: list[str] | None = None, queue_only: bool = False, days: int = 4, as_json: bool = False) -> int:
    findings = (validate_queue(Path(".")) or [Finding(OK, "queue", "คิวผ่านกฎทั้งหมด")]) if queue_only else run(days=days)
    print(json.dumps([asdict(f) for f in findings], ensure_ascii=False, indent=2) if as_json else render(findings))
    return exit_code(findings)
