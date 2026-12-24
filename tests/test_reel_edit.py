"""reel_edit: ตรวจ trim, ffmpeg graph และ error (ไม่เรียก ffmpeg จริง)"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import reel_edit


def test_parse_trim_variants():
    assert reel_edit.parse_trim(None, 8.0) == (0.0, 8.0)
    assert reel_edit.parse_trim("0.8:7.0", 8.0) == (0.8, 7.0)
    assert reel_edit.parse_trim("0.8:", 8.0) == (0.8, 8.0)
    assert reel_edit.parse_trim(":7.0", 8.0) == (0.0, 7.0)
    assert reel_edit.parse_trim("1:99", 8.0) == (1.0, 8.0)   # เกินความยาว = ตัดที่ท้ายคลิป


@pytest.mark.parametrize("spec", ["abc", "1:2:3", "5:5.1", "9:", "-1:3"])
def test_parse_trim_rejects(spec):
    with pytest.raises(ValueError):
        reel_edit.parse_trim(spec, 8.0)


def _segs(audio=True):
    return [
        {"path": Path("s.png"), "still": True, "start": 0.0, "end": 2.0, "has_audio": False},
        {"path": Path("a.mp4"), "still": False, "start": 0.5, "end": 3.5, "has_audio": audio},
    ]


def test_build_argv_with_logo_and_audio():
    argv = reel_edit.build_argv(_segs(), Path("o.mp4"), logo=Path("l.png"), opacity=0.6)
    graph = argv[argv.index("-filter_complex") + 1]
    assert "concat=n=2:v=1:a=1" in graph
    assert "colorchannelmixer=aa=0.6" in graph and "overlay=x=24:y=24" in graph
    assert "loudnorm" in graph and "atrim=0.5:3.5" in graph
    assert argv.count("-i") == 3 and argv[-1] == "o.mp4"


def test_build_argv_no_logo_silent():
    argv = reel_edit.build_argv(_segs(audio=False), Path("o.mp4"), logo=None, opacity=0.45)
    graph = argv[argv.index("-filter_complex") + 1]
    assert "overlay" not in graph and "loudnorm" not in graph and "anullsrc" in graph


def test_edit_validates_before_running(tmp_path):
    clip = tmp_path / "a.mp4"
    clip.write_bytes(b"x")
    with pytest.raises(ValueError):
        reel_edit.edit([], tmp_path / "o.mp4")
    with pytest.raises(ValueError):
        reel_edit.edit([clip], tmp_path / "o.mp4", opacity=2)
    with pytest.raises(ValueError):
        reel_edit.edit([clip], tmp_path / "o.mp4", trims=["0:1", "0:1"])
    with pytest.raises(RuntimeError):
        reel_edit.edit([tmp_path / "missing.mp4"], tmp_path / "o.mp4", runner=lambda *a, **k: None)


def test_edit_runs_ffmpeg_and_reports_failure(tmp_path):
    clip = tmp_path / "a.mp4"
    clip.write_bytes(b"x")
    calls = []

    def runner(argv, **kw):
        calls.append(argv)
        if argv[0] == "ffprobe":
            return SimpleNamespace(returncode=0, stdout="4.0\n" if "format=duration" in argv[-3] + argv[-4] else "0\n", stderr="")
        return SimpleNamespace(returncode=1, stdout="", stderr="boom")

    with pytest.raises(RuntimeError, match="boom"):
        reel_edit.edit([clip], tmp_path / "o.mp4", runner=runner)
    assert calls[-1][0] == "ffmpeg"


def test_pick_shots_orders_and_takes_newest_remake():
    names = ["shot2.mp4", "shot1.mp4", "shot1-v2.mp4", "shot1 (3).mp4", "clip.mp4", "final.mp4"]
    assert reel_edit.pick_shots(names) == ["shot1 (3).mp4", "shot2.mp4"]
    assert reel_edit.pick_shots(["Shot-1.MOV", "shot_2.mov"]) == ["Shot-1.MOV", "shot_2.mov"]


@pytest.mark.parametrize("names", [["shot1.mp4"], ["clip.mp4", "clip2.mp4"], ["shot1.mp4", "shot1-v2.mp4"], []])
def test_pick_shots_needs_two_shot_numbers(names):
    assert reel_edit.pick_shots(names) is None


def test_parse_overrides():
    trims, op = reel_edit.parse_overrides("# แก้มือ\nshot1.mp4 0.9:7.4\nopacity 0.60\n")
    assert trims == {"shot1.mp4": "0.9:7.4"} and op == 0.6
    assert reel_edit.parse_overrides("") == ({}, None)
    with pytest.raises(ValueError):
        reel_edit.parse_overrides("shot1.mp4")
    with pytest.raises(ValueError):
        reel_edit.parse_overrides("opacity high")


def test_build_argv_with_music_ducks_under_voice():
    argv = reel_edit.build_argv(_segs(), Path("o.mp4"), logo=Path("l.png"), opacity=0.45, music=Path("m.mp3"))
    graph = argv[argv.index("-filter_complex") + 1]
    assert "sidechaincompress" in graph and "amix=inputs=2" in graph and "normalize=0" in graph
    assert "[3:a]aresample" in graph and "atrim=0:5.000" in graph and "afade=t=out:st=3.500" in graph   # เพลง = input ที่ 3 (หลังช็อต 2 + โลโก้)
    assert argv[argv.index("-stream_loop") + 3] == "m.mp3"


_JSON = """[Parsed_loudnorm_0 @ 0x1]
{
\t"input_i" : "-20.10",
\t"input_tp" : "-3.20",
\t"input_lra" : "4.00",
\t"input_thresh" : "-30.50",
\t"output_i" : "-15.20",
\t"target_offset" : "0.20"
}
"""


def test_parse_measure_and_linear_second_pass():
    m = reel_edit.parse_measure("noise\n" + _JSON)
    assert m and m["input_i"] == "-20.10"
    assert reel_edit.parse_measure("no json here") is None
    assert reel_edit.parse_measure(_JSON.replace('"-20.10"', '"-inf"')) is None
    argv = reel_edit.build_argv(_segs(), Path("o.mp4"), logo=None, opacity=0.45, measured=m)
    graph = argv[argv.index("-filter_complex") + 1]
    assert "measured_I=-20.10" in graph and "linear=true" in graph
    dyn = reel_edit.build_argv(_segs(), Path("o.mp4"), logo=None, opacity=0.45)
    assert "linear=true" not in dyn[dyn.index("-filter_complex") + 1]
