from datetime import datetime, timedelta
from pathlib import Path
import json
import os

from PIL import Image

from scripts import flow_prep, review_sheet, snippet_open
from scripts.prepare_assets import IMAGE_NAMES


def _pack(root: Path, name: str, video=True, date="2026-12-14") -> Path:
    d = root / "scheduled" / name
    (d / "generated").mkdir(parents=True)
    for n in IMAGE_NAMES:
        Image.new("RGB", (64, 64), (200, 100, 50)).save(d / "generated" / n)
    (d / "product.json").write_text(json.dumps({"video_recommended": video, "target_post_date": date}))
    return d


def test_parse_snippet_path():
    assert snippet_open.parse_snippet_path("x\npbcopy < output/.handoff/a.js\n") == Path("output/.handoff/a.js")
    assert snippet_open.parse_snippet_path("") is None


def test_cookie_note(tmp_path):
    f = tmp_path / ".shopee_session.json"
    assert "ไม่มี" in snippet_open.cookie_note(tmp_path)
    f.write_text("{}")
    now = datetime.now()
    assert snippet_open.cookie_note(tmp_path, now) is None
    old = (now - timedelta(days=5)).timestamp()
    os.utime(f, (old, old))
    assert "ใกล้หมด" in snippet_open.cookie_note(tmp_path, now)


def test_flow_prep(tmp_path):
    from datetime import date
    root = tmp_path / "output"
    p = _pack(root, "2026-12-14_1200-x")
    _pack(root, "2026-12-14_2100-y", video=False)
    assert flow_prep.candidate_packs(root, 7, date(2026, 12, 12)) == [p]
    dest = flow_prep.prep(p, tmp_path / "desk")
    assert (dest / "01-hero.png").exists() and (dest / "prompt.txt").read_text().strip()


def test_review_sheet_jpg(tmp_path):
    p = _pack(tmp_path, "a")
    out = review_sheet.build_sheet([p], tmp_path / "r.jpg")
    assert out.exists() and out.read_bytes()[:2] == b"\xff\xd8"
