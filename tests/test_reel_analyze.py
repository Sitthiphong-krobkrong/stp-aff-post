"""reel_analyze: หาช่วงเสียงพูดจากระดับเสียง (ข้อมูลสังเคราะห์)"""
import numpy as np

from scripts import reel_analyze


def _levels(parts):
    return np.concatenate([np.full(int(sec / reel_analyze.HOP_S), db) for sec, db in parts])


def test_speech_span_finds_start_and_end_of_talking():
    lv = _levels([(1.0, -38), (3.0, -15), (0.3, -38), (2.0, -18), (2.0, -38)])
    start, end = reel_analyze.speech_span_from_levels(lv)
    assert abs(start - 1.0) < 0.1 and abs(end - 6.3) < 0.1


def test_short_thud_alone_is_not_speech():
    lv = _levels([(3.0, -38), (0.1, -10), (3.0, -38)])
    assert reel_analyze.speech_span_from_levels(lv) is None


def test_steady_noise_or_silence_is_not_speech():
    assert reel_analyze.speech_span_from_levels(_levels([(5.0, -38)])) is None
    assert reel_analyze.speech_span_from_levels(_levels([(5.0, -90)])) is None


def test_missing_file_gives_none(tmp_path):
    assert reel_analyze.speech_span(tmp_path / "nope.mp4") is None
    assert reel_analyze.corner_texture(tmp_path / "nope.mp4") is None
