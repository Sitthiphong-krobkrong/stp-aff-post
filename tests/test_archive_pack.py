import json
from pathlib import Path

import pytest

from scripts import archive_pack, pack_status


def _mk(d: Path, iid: str) -> Path:
    d.mkdir(parents=True)
    (d / "product.json").write_text(json.dumps({"item_id": iid}))
    return d


def test_duplicates_detected_and_archived(tmp_path):
    root = tmp_path / "output"
    _mk(root / "scheduled" / "2026-12-14_1200-a", "111")
    dup = _mk(root / "research/01-scrapes/prepare-2026-12-14/111-a", "111")
    keep = _mk(root / "research/01-scrapes/prepare-2026-12-19/222-b", "222")
    assert archive_pack.duplicate_prepare_copies(root) == [dup]
    assert pack_status.pack_dirs(root) == [keep]  # status ข้ามสำเนา
    dest = archive_pack.archive(dup, "duplicate", root)
    assert dest.exists() and not dup.exists()
    idx = json.loads((root / "archive" / "index.json").read_text())
    assert idx[0]["item_id"] == "111" and idx[0]["reason"] == "duplicate"


def test_dry_run_moves_nothing(tmp_path, capsys):
    root = tmp_path / "output"
    p = _mk(root / "research/01-scrapes/prepare-x/333-c", "333")
    assert archive_pack.main(["--root", str(root), str(p), "--reason", "dropped"]) == 0
    assert p.exists() and "dry-run" in capsys.readouterr().out


def test_refuses_live_dirs_and_non_pack(tmp_path):
    root = tmp_path / "output"
    live = _mk(root / "scheduled" / "x", "9")
    with pytest.raises(ValueError):
        archive_pack.archive(live, "dropped", root)
    with pytest.raises(ValueError):
        archive_pack.archive(tmp_path, "dropped", root)


def test_name_collision(tmp_path):
    root = tmp_path / "output"
    a = _mk(root / "research/01-scrapes/prepare-x/1-a", "1")
    d1 = archive_pack.archive(a, "stale", root)
    b = _mk(root / "research/01-scrapes/prepare-x/1-a", "1")
    d2 = archive_pack.archive(b, "stale", root)
    assert d1 != d2
