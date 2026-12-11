import json
import os
import shutil
import subprocess

import pytest

from scripts import video_ingest as vi

OK = {"w": 720, "h": 1280, "codec": "h264", "duration": 12.0, "size": 5_000_000}


def test_check_pass():
    assert vi.check(OK) == []


@pytest.mark.parametrize("patch,word", [
    ({"duration": 5.0}, "duration"), ({"duration": 30.0}, "duration"),
    ({"w": 1280, "h": 720}, "aspect"), ({"w": 270, "h": 480}, "ความละเอียด"),
    ({"codec": "vp9"}, "codec"), ({"size": 2_000_000_000}, "ไฟล์ใหญ่"),
])
def test_check_fail(patch, word):
    assert any(word in e for e in vi.check({**OK, **patch}))


def test_stage(tmp_path):
    assert vi.stage(tmp_path) == "none"
    (tmp_path / "video-candidate.md").write_text("x")
    assert vi.stage(tmp_path) == "candidate"
    (tmp_path / "video-flow.md").write_text("x")
    assert vi.stage(tmp_path) == "flow_ready"
    (tmp_path / "video.mp4").write_bytes(b"x")
    assert vi.stage(tmp_path) == "video_ready"
    (tmp_path / "post.json").write_text(json.dumps({"fb_scheduled": {"reel": "1"}}))
    assert vi.stage(tmp_path) == "scheduled"


def test_find_new_video_skips_old_and_partial(tmp_path):
    old = tmp_path / "old.mp4"; old.write_bytes(b"x"); os.utime(old, (100, 100))
    (tmp_path / "a.mp4.crdownload").write_bytes(b"x")
    assert vi.find_new_video(1000, tmp_path) is None
    new = tmp_path / "new.mp4"; new.write_bytes(b"x")
    assert vi.find_new_video(1000, tmp_path) == new


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg missing")
def test_ingest_real_video(tmp_path):
    pack, dl = tmp_path / "pack", tmp_path / "dl"
    pack.mkdir(); dl.mkdir()
    (pack / "video-flow.md").write_text("x"); os.utime(pack / "video-flow.md", (1, 1))
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=720x1280:d=12:r=24",
                    "-pix_fmt", "yuv420p", str(dl / "v.mp4")], check=True)
    res = vi.ingest(pack, folder=dl)
    assert res["ok"] and (pack / "video.mp4").exists() and not (dl / "v.mp4").exists()


def test_ingest_none(tmp_path):
    assert vi.ingest(tmp_path, folder=tmp_path)["ok"] is False
