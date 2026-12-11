"""
Unit tests สำหรับ helper/gate ใน scripts/pipeline.py ที่ยังไม่มี test:
_is_real_item_id, _folder_name_to_product_name, _scan_item_ids, _load_veto/_load_override,
heartbeat + stale_jobs, _date_filled, _reserved_from_shortlists
"""

import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import pipeline

BKK = ZoneInfo("Asia/Bangkok")


@pytest.mark.parametrize("value,expected", [
    ("12345678901", True),
    ("", False),
    ("abc123", False),
    ("123-456", False),
    ("TBD", False),
    ("١٢٣", True),  # str.isdigit() รับเลขอารบิกอินเดีย -- บันทึกพฤติกรรมปัจจุบันไว้
])
def test_is_real_item_id(value, expected):
    assert pipeline._is_real_item_id(value) is expected


@pytest.mark.parametrize("folder,expected", [
    ("2026-11-30-seagull-milk-frother", "seagull milk frother"),
    ("2026-12-13_2100-dust-mite-spray", "dust mite spray"),  # รูปแบบ slot YYYY-MM-DD_HHMM-
    ("plain-name", "plain name"),
    ("2026-12-01", "2026 12 01"),  # ไม่มีชื่อ: fallback แทน - ด้วยช่องว่าง
])
def test_folder_name_to_product_name(folder, expected):
    assert pipeline._folder_name_to_product_name(folder) == expected


def test_scan_item_ids_skips_missing_dir_bad_json_and_empty_id(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "product.json").write_text(json.dumps({"item_id": 111}))
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "product.json").write_text("{not json")
    (tmp_path / "c").mkdir()
    (tmp_path / "c" / "product.json").write_text(json.dumps({"item_id": ""}))
    (tmp_path / "d" / "e").mkdir(parents=True)
    (tmp_path / "d" / "e" / "product.json").write_text(json.dumps({"item_id": "222"}))
    ids = pipeline._scan_item_ids((tmp_path, tmp_path / "nope"))
    assert ids == {"111", "222"}  # int ถูก cast เป็น str


def test_load_veto_missing_file_is_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "VETO_PATH", tmp_path / "veto.json")
    monkeypatch.setattr(pipeline, "ARCHIVE_INDEX_PATH", tmp_path / "no-archive.json")
    assert pipeline._load_veto() == (set(), [])


def test_load_veto_reads_ids_and_lowercases_keywords(tmp_path, monkeypatch):
    p = tmp_path / "veto.json"
    p.write_text(json.dumps({"item_ids": {"123": "เหตุผล"}, "keywords": ["XF36", "Eyelet"]}))
    monkeypatch.setattr(pipeline, "VETO_PATH", p)
    monkeypatch.setattr(pipeline, "ARCHIVE_INDEX_PATH", tmp_path / "no-archive.json")
    ids, kws = pipeline._load_veto()
    assert ids == {"123"} and kws == ["xf36", "eyelet"]


def test_load_override_section(tmp_path, monkeypatch):
    p = tmp_path / "ov.json"
    p.write_text(json.dumps({"commission": {"999": "ok"}, "name_similar": {"888": "ok"}}))
    monkeypatch.setattr(pipeline, "OVERRIDE_PATH", p)
    assert pipeline._load_override("commission") == {"999"}
    assert pipeline._load_override("name_similar") == {"888"}
    assert pipeline._load_override("unknown") == set()
    monkeypatch.setattr(pipeline, "OVERRIDE_PATH", tmp_path / "missing.json")
    assert pipeline._load_override("commission") == set()


# ---------------------------------------------------------------------------
# heartbeat / stale_jobs
# ---------------------------------------------------------------------------

@pytest.fixture
def hb(tmp_path, monkeypatch):
    p = tmp_path / "logs" / "last_run.json"
    monkeypatch.setattr(pipeline, "HEARTBEAT_PATH", p)
    return p


def test_heartbeat_creates_file_and_merges_jobs(hb):
    pipeline._heartbeat("check-ready")
    pipeline._heartbeat("mark-published")
    data = json.loads(hb.read_text())
    assert set(data) == {"check-ready", "mark-published"}
    datetime.fromisoformat(data["check-ready"])  # ต้อง parse ได้


def test_stale_jobs_no_file_is_empty(hb):
    assert pipeline.stale_jobs() == []


def test_stale_jobs_flags_only_old_daily_jobs(hb):
    now = datetime(2026, 12, 11, 12, 0, tzinfo=BKK)
    old = (now - timedelta(hours=pipeline.HEARTBEAT_MAX_HOURS + 1)).isoformat()
    fresh = (now - timedelta(hours=1)).isoformat()
    hb.parent.mkdir(parents=True)
    hb.write_text(json.dumps({"check-ready": old, "mark-published": fresh, "weekly-report": old}))
    out = pipeline.stale_jobs(now)
    assert len(out) == 1 and out[0].startswith("check-ready")  # weekly ไม่ถูกนับ


def test_stale_jobs_boundary_exactly_max_is_not_stale(hb):
    now = datetime(2026, 12, 11, 12, 0, tzinfo=BKK)
    ts = (now - timedelta(hours=pipeline.HEARTBEAT_MAX_HOURS)).isoformat()
    hb.parent.mkdir(parents=True)
    hb.write_text(json.dumps({"check-ready": ts}))
    assert pipeline.stale_jobs(now) == []


# ---------------------------------------------------------------------------
# _date_filled / _reserved_from_shortlists
# ---------------------------------------------------------------------------

@pytest.fixture
def dirs(tmp_path, monkeypatch):
    for name in ("READY_DIR", "SCHEDULED_DIR"):
        monkeypatch.setattr(pipeline, name, tmp_path / name.lower())
    monkeypatch.setattr(pipeline, "HANDOFF_DIR", tmp_path / "handoff")
    return tmp_path


def test_date_filled_needs_all_slots_across_ready_and_scheduled(dirs):
    (dirs / "ready_dir" / "2026-12-20_1200-a").mkdir(parents=True)
    assert pipeline._date_filled("2026-12-20") is False
    (dirs / "scheduled_dir" / "2026-12-20_2100-b").mkdir(parents=True)
    assert pipeline._date_filled("2026-12-20") is True
    assert pipeline._date_filled("2026-12-21") is False


def test_date_filled_handles_missing_dirs(dirs):
    assert pipeline._date_filled("2026-12-20") is False


def _shortlist(dirs, d, primaries):
    (dirs / "handoff").mkdir(exist_ok=True)
    (dirs / "handoff" / f"shortlist-{d}.json").write_text(json.dumps({"primaries": primaries}))


def test_reserved_ignores_past_and_skip_date(dirs):
    _shortlist(dirs, "2026-12-10", [{"item_id": "1", "product_type": "fan"}])   # อดีต
    _shortlist(dirs, "2026-12-12", [{"item_id": "2", "product_type": "lamp"}])
    _shortlist(dirs, "2026-12-13", [{"item_id": "3", "product_type": "mop"}])   # skip
    ids, types = pipeline._reserved_from_shortlists(date(2026, 12, 11), skip_date="2026-12-13")
    assert ids == {"2"}
    assert len(types) == 1


def test_reserved_includes_today_and_handles_no_dir(dirs):
    assert pipeline._reserved_from_shortlists(date(2026, 12, 11)) == (set(), set())
    _shortlist(dirs, "2026-12-11", [{"item_id": 7, "product_type": "fan"}])
    ids, _ = pipeline._reserved_from_shortlists(date(2026, 12, 11))
    assert ids == {"7"}
