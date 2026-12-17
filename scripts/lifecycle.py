"""
lifecycle — ย้าย package ตามสถานะ + เช็คความพร้อมรายวัน + import report ใหม่ (0 AI tokens)

ออกแบบให้รันจาก launchd ได้ (idempotent, รันซ้ำไม่พัง):
    python3 scripts/pipeline.py mark-scheduled --date 2026-12-12      # ready-to-post -> scheduled
    python3 scripts/pipeline.py mark-published [--dry-run] [--notify] # scheduled -> published + index
    python3 scripts/pipeline.py check-ready [--days 2] [--notify]     # มี package ครบทุกรอบไหม
    python3 scripts/pipeline.py import-reports [--notify]             # import CSV ใหม่ใน click-reports/

Hard boundary: ไม่แตะ Facebook และไม่ publish เอง — แค่ย้ายไฟล์ใน output/ ตามเวลาที่ STP ตั้งไว้
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.product_type import normalize_product_type

TZ = ZoneInfo("Asia/Bangkok")
DEFAULT_GRACE_MINUTES = 10

# ชื่อ folder มาตรฐาน: YYYY-MM-dd_HHmm-<product>
_SLOT_DIR_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})_(\d{2})(\d{2})-")
_SLOT_TIME_RE = re.compile(r"^(\d{1,2}):?(\d{2})$")


@dataclass
class LifecycleResult:
    moved: list[str] = field(default_factory=list)
    pending: list[str] = field(default_factory=list)
    skipped: dict[str, str] = field(default_factory=dict)  # folder -> reason

    def to_dict(self) -> dict:
        return {"moved": self.moved, "pending": self.pending, "skipped": self.skipped}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _write_json_atomic(path: Path, data) -> None:
    """เขียนผ่าน temp file แล้ว replace — กันไฟล์พังถ้า process ตายกลางทาง"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _package_dirs(root: Path) -> list[Path]:
    if not root.exists():
        return []
    return sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))


def package_slot(pkg: Path) -> datetime | None:
    """เวลาโพสต์ของ package (Asia/Bangkok): ชื่อ folder ก่อน แล้วค่อย post.json / product.json"""
    m = _SLOT_DIR_RE.match(pkg.name)
    if m:
        try:
            d = date.fromisoformat(m.group(1))
            return datetime(d.year, d.month, d.day, int(m.group(2)), int(m.group(3)), tzinfo=TZ)
        except ValueError:
            return None
    for name in ("post.json", "product.json"):
        meta = _read_json(pkg / name)
        d_raw, t_raw = meta.get("target_post_date"), meta.get("target_post_slot")
        if not d_raw or not t_raw:
            continue
        tm = _SLOT_TIME_RE.match(str(t_raw).strip())
        if not tm:
            continue
        try:
            d = date.fromisoformat(str(d_raw))
            return datetime(d.year, d.month, d.day, int(tm.group(1)), int(tm.group(2)), tzinfo=TZ)
        except ValueError:
            continue
    return None


def _index_entry(pkg: Path, slot: datetime) -> dict | None:
    """สร้าง entry ของ published_index.json จาก product.json (fallback post.json)"""
    meta = _read_json(pkg / "product.json") or _read_json(pkg / "post.json")
    item_id = str(meta.get("item_id", "")).strip()
    if not item_id:
        return None
    raw_type = str(meta.get("product_type", "")).strip()
    norm = normalize_product_type(raw_type) if raw_type else ""
    entry = {
        "item_id": item_id,
        "product_type": norm or raw_type,
        "posted_date": slot.date().isoformat(),
        "folder": pkg.name,
        "post_time": slot.strftime("%H:%M"),
    }
    if norm and raw_type and norm != raw_type:
        entry["product_type_raw"] = raw_type
    return entry


def _load_index(path: Path) -> list[dict]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))  # ไฟล์พัง -> หยุด ไม่เขียนทับ
    if not isinstance(data, list):
        raise ValueError(f"{path} ต้องเป็น JSON list")
    return data


# ---------------------------------------------------------------------------
# mark-scheduled: ready-to-post -> scheduled (หลัง STP ตั้งเวลาใน Facebook แล้ว)
# ---------------------------------------------------------------------------

def mark_scheduled(
    target_date: str,
    ready_dir: Path,
    scheduled_dir: Path,
    dry_run: bool = False,
) -> LifecycleResult:
    date.fromisoformat(target_date)  # validate
    result = LifecycleResult()
    for pkg in _package_dirs(ready_dir):
        if not pkg.name.startswith(f"{target_date}_"):
            continue  # ข้าม pending-slot และวันอื่น
        dest = scheduled_dir / pkg.name
        if dest.exists():
            result.skipped[pkg.name] = "already_in_scheduled"
            continue
        if not dry_run:
            scheduled_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(pkg), str(dest))
        result.moved.append(pkg.name)
    return result


# ---------------------------------------------------------------------------
# mark-published: scheduled -> published + published_index.json (หลังเวลาโพสต์ผ่านไปแล้ว)
# ---------------------------------------------------------------------------

def mark_published(
    scheduled_dir: Path,
    published_dir: Path,
    index_path: Path,
    now: datetime | None = None,
    grace_minutes: int = DEFAULT_GRACE_MINUTES,
    dry_run: bool = False,
) -> LifecycleResult:
    now = now or datetime.now(TZ)
    result = LifecycleResult()
    index = _load_index(index_path)
    known_folders = {str(e.get("folder", "")) for e in index}
    index_changed = False

    for pkg in _package_dirs(scheduled_dir):
        slot = package_slot(pkg)
        if slot is None:
            result.skipped[pkg.name] = "unknown_post_time"
            continue
        if now < slot + timedelta(minutes=grace_minutes):
            result.pending.append(pkg.name)
            continue
        dest = published_dir / pkg.name
        if dest.exists():
            # มีใน published แล้ว (ย้ายมือไปก่อน) — ไม่ merge/overwrite ให้ STP ตัดสินเอง
            result.skipped[pkg.name] = "already_in_published"
            continue
        entry = _index_entry(pkg, slot)
        if entry is None:
            result.skipped[pkg.name] = "missing_item_id"
            continue
        if not dry_run:
            published_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(pkg), str(dest))
            if entry["folder"] not in known_folders:
                index.append(entry)
                known_folders.add(entry["folder"])
                index_changed = True
        result.moved.append(pkg.name)

    if index_changed:
        _write_json_atomic(index_path, index)
    return result


# ---------------------------------------------------------------------------
# check-ready: ทุกรอบโพสต์ของ N วันข้างหน้ามี package (ready-to-post หรือ scheduled) ไหม
# ---------------------------------------------------------------------------

def check_ready(
    ready_dir: Path,
    scheduled_dir: Path,
    post_times: list[str],
    today: date | None = None,
    days: int = 2,
) -> dict:
    today = today or datetime.now(TZ).date()
    names = [p.name for p in _package_dirs(ready_dir) + _package_dirs(scheduled_dir)]
    scheduled_names = [p.name for p in _package_dirs(scheduled_dir)]
    report: dict[str, dict[str, list[str]]] = {}
    legacy_scheduled: dict[str, list[str]] = {}
    missing: list[str] = []
    for offset in range(1, days + 1):
        d = (today + timedelta(days=offset)).isoformat()
        report[d] = {}
        for t in post_times:
            prefix = f"{d}_{t.replace(':', '')}-"
            found = [n for n in names if n.startswith(prefix)]
            if not found and t == "19:30":
                found = [n for n in scheduled_names if n.startswith(f"{d}_2100-")]
                if found:
                    legacy_scheduled[d] = found
            report[d][t] = found
            if not found:
                missing.append(f"{d} {t}")
    return {"today": today.isoformat(), "slots": report, "legacy_scheduled": legacy_scheduled,
            "missing": missing, "ok": not missing}


# ---------------------------------------------------------------------------
# import-reports: import CSV ใหม่/ที่เปลี่ยนใน click-reports/ (จำ hash ไฟล์ที่ import แล้ว)
# ---------------------------------------------------------------------------

def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def import_new_reports(reports_dir: Path, state_path: Path, importer=None) -> LifecycleResult:
    """import เฉพาะไฟล์ที่ยังไม่เคย import (เทียบ sha256) — กัน aggregate report ถูกนับซ้ำ"""
    if importer is None:
        from scripts.import_performance import import_csv as importer
    result = LifecycleResult()
    state = _read_json(state_path)
    if not reports_dir.exists():
        return result
    for csv_path in sorted(reports_dir.glob("*.csv")):
        digest = _sha256(csv_path)
        if state.get(csv_path.name) == digest:
            continue
        try:
            importer(str(csv_path))
        except Exception as exc:  # noqa: BLE001 — log แล้วไปไฟล์ถัดไป ไม่ mark ว่า import แล้ว
            result.skipped[csv_path.name] = f"error: {exc}"
            continue
        state[csv_path.name] = digest
        result.moved.append(csv_path.name)
    if result.moved:
        _write_json_atomic(state_path, state)
    return result


# ---------------------------------------------------------------------------
# macOS notification (ไม่ต้องใช้ AI)
# ---------------------------------------------------------------------------

def notify(title: str, message: str, **kw) -> None:
    """ส่ง ntfy (มือถือ) + fallback macOS — logic อยู่ใน scripts/notify.py"""
    from scripts import notify as _n
    _n.notify(title, message, **kw)
