from __future__ import annotations

import subprocess
import sys
from datetime import date, datetime, timedelta

from scripts import lifecycle
from scripts import weekly_report as wr
from scripts.caption_lint import lint_shopee_video
from scripts.reel_ready import check_reels

OK = "บรรทัดหนึ่ง\nบรรทัดสอง\n#หมอน #STPPicks"


def _proc(stdout="", code=0):
    return subprocess.CompletedProcess([], code, stdout=stdout, stderr="")


def _folder(root, name, caption=OK, final=True):
    d = root / name
    d.mkdir(parents=True)
    if final:
        (d / "final.mp4").write_bytes(b"x")
    if caption is not None:
        (d / "caption-shopee-video.txt").write_text(caption, encoding="utf-8")


def test_lint_shopee_video_limit_is_150_code_points():
    tag = " #STPPicks"
    assert lint_shopee_video("ก" * (150 - len(tag)) + tag + "\n") == []
    assert lint_shopee_video("ก" * (151 - len(tag)) + tag) == ["ยาว 151 ตัว (เกิน 150)"]
    assert lint_shopee_video("สั้นๆ #STPPicksX") == ["ไม่มี #STPPicks"]


def test_local_reel_found_without_reading_drive(tmp_path):
    _folder(tmp_path, "2026-12-28-neck-pillow")

    def runner(*a, **k):
        raise AssertionError("ไม่ควรอ่าน Drive")

    out = check_reels(["2026-12-28"], "2026-12-27", tmp_path, runner=runner)
    assert out == {"video": {"2026-12-28": "2026-12-28-neck-pillow"}, "warnings": {}}


def test_drive_fallback_and_caption_warning(tmp_path):
    _folder(tmp_path, "2026-12-28-no-final", final=False)
    _folder(tmp_path, "2026-12-30-glass", caption="ไม่มีแท็ก")
    listing = "2-ready/\n2-ready/2026-12-28-pillow/\n2-ready/2026-12-28-pillow/final.mp4\n"

    def runner(argv, **k):
        return _proc(listing) if argv[1] == "lsf" else _proc(code=3)

    out = check_reels(["2026-12-28", "2026-12-29"], "2026-12-27", tmp_path, runner=runner)
    assert out["video"] == {"2026-12-28": "2026-12-28-pillow", "2026-12-29": None}
    assert out["warnings"] == {"2026-12-28-pillow": ["ไม่มี caption-shopee-video.txt"],
                               "2026-12-30-glass": ["ไม่มี #STPPicks"]}


def test_drive_error_is_not_fatal(tmp_path):
    out = check_reels(["2026-12-28"], "2026-12-27", tmp_path, runner=lambda *a, **k: _proc(code=1))
    assert out["video"] == {"2026-12-28": None}


class _Resp:
    content = b"x"
    status_code = 200

    def __init__(self, body):
        self.body = body

    def json(self):
        return self.body


class _Session:
    """จำลอง Graph: Reel 1 ตัวใหม่ (อัปโหลดเก่า เผยแพร่ใหม่) + 1 ตัวเก่า"""

    def __init__(self, now):
        self.stamp = {"9_p1": now, "9_p2": now - timedelta(days=30)}

    def get(self, url, **k):
        path = url.split("/", 4)[-1]
        if k["params"].get("fields") == "access_token":
            return _Resp({})
        if path == "9/video_reels":
            return _Resp({"data": [{"id": "v1", "post_id": "p1", "description": "hook หนึ่ง\nต่อ"},
                                   {"id": "v2", "post_id": "p2", "description": "เก่า"}]})
        if path in self.stamp:
            return _Resp({"created_time": self.stamp[path].strftime("%Y-%m-%dT%H:%M:%S%z")})
        if path == "v1/video_insights":
            return _Resp({"data": [{"name": "blue_reels_play_count", "values": [{"value": 28}]},
                                   {"name": "post_video_avg_time_watched", "values": [{"value": 4582}]}]})
        return _Resp({"likes": {"summary": {"total_count": 2}}, "comments": {"summary": {"total_count": 0}}})


def test_fetch_reels_records_published_reels_and_renders_table(tmp_path):
    now = datetime(2026, 12, 29, 8, 0, tzinfo=wr.TZ)
    cache = tmp_path / "c.json"
    env = {"FB_PAGE_ID": "9", "FB_PAGE_TOKEN": "SECRET"}
    found = wr.fetch_reels(now - timedelta(days=2), cache, session=_Session(now - timedelta(hours=20)), env=env)
    assert found == ["v1"]
    assert "SECRET" not in cache.read_text(encoding="utf-8")
    table = "\n".join(wr.reel_section(wr._read(cache), now - timedelta(days=2), now))
    assert "| 28/12 12:00 | 28 | 2 | 0 | 0 | 4.6 | hook หนึ่ง |" in table


def test_session_retries_get_only():
    retry = wr._session().get_adapter("https://graph.facebook.com").max_retries
    assert retry.total == 5 and set(retry.allowed_methods) == {"GET"}


def test_check_ready_imports_without_numpy():
    """launchd check-ready ใช้ python ที่ไม่มี numpy"""
    code = "import sys; sys.modules['numpy'] = None; import scripts.reel_ready, scripts.drive_sync"
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=False)
    assert proc.returncode == 0, proc.stderr


def test_no_image_slot_warning_after_image_posts_end(tmp_path):
    rep = lifecycle.check_ready(tmp_path / "r", tmp_path / "s", ["12:00", "19:30"], today=date(2026, 12, 26),
                                days=2, image_end=lifecycle.IMAGE_POSTS_END)
    assert rep["missing"] == ["2026-12-27 12:00", "2026-12-27 19:30"]


def test_hand_scheduled_reel_click_counts_as_real():
    now = datetime(2026, 12, 29, 8, 0, tzinfo=wr.TZ)
    times = wr.manual_reel_times({"published": {"11111111": "2026-12-28"}}, {})

    def click(item, hour):
        return {"t": datetime(2026, 12, 28, hour, 0, tzinfo=wr.TZ), "sub": "x-V", "item_id": item,
                "variant": "V", "ref": "Facebook"}

    clicks = [click("11111111", 13), click("11111111", 9), click("22222222", 13)]
    md = wr.build([], clicks, {}, {}, {}, 2, now, reel_times=times)
    assert [c["kind"] for c in clicks] == ["real", "pre", "other"]
    assert "data/reels.json` — 22222222" in md
