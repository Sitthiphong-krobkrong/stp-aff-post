"""
Unit tests สำหรับ scripts/overlay.py — geometry / lint / placement / package flow (ไม่ใช้ network)
"""

import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import overlay


@pytest.fixture
def font():
    return overlay._find_font(40)


def _solid(path: Path, size=(400, 400), color=(120, 120, 120)):
    Image.new("RGB", size, color).save(path)
    return path


def test_quad_bezier_endpoints_and_step_count():
    pts = overlay._quad_bezier((0, 0), (50, 100), (100, 0), steps=10)
    assert len(pts) == 11
    assert pts[0] == (0, 0)
    assert pts[-1] == (100, 0)
    assert pts[5] == (50, 50)  # กึ่งกลาง t=0.5


def test_text_box_size_multiline_grows_in_height(font):
    w1, h1 = overlay._text_box_size("ทดสอบ", font)
    w2, h2 = overlay._text_box_size("ทดสอบ\nทดสอบ", font)
    assert h2 > h1 * 2 - 1  # สองบรรทัด + gap
    assert w2 == w1


def test_lint_clean_callout_has_no_problems(font):
    c = {"text": "ทดสอบ", "x": 0.3, "y": 0.2, "tx": 0.45, "ty": 0.45}
    assert overlay.lint_arrow_callout(c, 800, 800, font) == []


def test_lint_target_out_of_image(font):
    c = {"text": "ทดสอบ", "x": 0.3, "y": 0.2, "tx": 1.2, "ty": 0.5}
    assert "target_out_of_image" in overlay.lint_arrow_callout(c, 800, 800, font)


def test_lint_text_too_close_to_edge_is_flagged(font):
    c = {"text": "ทดสอบ", "x": 0.0, "y": 0.5, "tx": 0.7, "ty": 0.7}
    assert "text_moved_to_fit_margin" in overlay.lint_arrow_callout(c, 800, 800, font)


def test_lint_target_inside_text_box(font):
    c = {"text": "ทดสอบ", "x": 0.5, "y": 0.5, "tx": 0.5, "ty": 0.5}
    assert "target_inside_text_box" in overlay.lint_arrow_callout(c, 800, 800, font)


def test_auto_place_text_stays_inside_margin_and_away_from_target(font):
    img = Image.new("RGB", (800, 800), (100, 100, 100))
    tx, ty = 600, 600
    cx, cy = overlay.auto_place_text(img, "ทดสอบ", tx, ty, font)
    bw, bh = overlay._text_box_size("ทดสอบ", font)
    pad = int(800 * 0.055)
    assert pad <= cx - bw // 2 and cx + bw // 2 <= 800 - pad
    assert pad <= cy - bh // 2 and cy + bh // 2 <= 800 - pad
    assert not (cx - bw // 2 <= tx <= cx + bw // 2 and cy - bh // 2 <= ty <= cy + bh // 2)


def test_auto_place_text_prefers_flat_area_over_busy_area(font):
    # ครึ่งซ้ายเรียบ ครึ่งขวามี pattern ถี่ -> ต้องวางฝั่งซ้าย
    img = Image.new("RGB", (800, 800), (100, 100, 100))
    px = img.load()
    for x in range(400, 800):
        for y in range(800):
            px[x, y] = (255, 0, 0) if (x // 16 + y // 16) % 2 else (0, 0, 255)
    cx, _ = overlay.auto_place_text(img, "ทดสอบ", 400, 400, font)
    assert cx < 400


def test_arrow_style_callout_changes_pixels_and_keeps_size(tmp_path):
    src = _solid(tmp_path / "a.png", (600, 600))
    out = overlay.overlay_callouts(
        src, [{"text": "จุดนี้", "style": "arrow", "x": 0.25, "y": 0.2, "tx": 0.45, "ty": 0.45}],
        tmp_path / "o.png")
    a, b = Image.open(src).convert("RGBA"), Image.open(out)
    assert b.size == a.size
    assert a.tobytes() != b.tobytes()


def test_arrow_style_auto_places_when_xy_missing(tmp_path):
    src = _solid(tmp_path / "a.png", (600, 600))
    out = overlay.overlay_callouts(
        src, [{"text": "จุดนี้", "style": "arrow", "tx": 0.7, "ty": 0.7}], tmp_path / "o.png")
    assert out.exists()


def test_default_output_path_adds_annotated_suffix(tmp_path):
    src = _solid(tmp_path / "pic.png")
    out = overlay.overlay_callouts(src, [{"text": "ก", "x": 0.5, "y": 0.5}])
    assert out == tmp_path / "pic-annotated.png"
    assert out.exists()


def test_empty_callouts_leaves_image_unchanged(tmp_path):
    src = _solid(tmp_path / "pic.png")
    out = overlay.overlay_callouts(src, [], tmp_path / "o.png")
    assert Image.open(src).convert("RGBA").tobytes() == Image.open(out).tobytes()


def test_overlay_package_annotates_exact_and_prefix_match_and_skips_missing(tmp_path):
    gen = tmp_path / "generated"
    gen.mkdir()
    _solid(gen / "01-hero.png")
    _solid(gen / "02-detail-v2.png")
    cm = [{"text": "ก", "x": 0.5, "y": 0.5}]
    res = overlay.overlay_package(tmp_path, {
        "01-hero.png": cm,
        "02-detail.png": cm,       # match แบบ prefix (stem) ไม่ได้ เพราะ stem = 02-detail -> 02-detail-v2
        "99-missing.png": cm,
    })
    names = sorted(p.name for p in res)
    assert names == ["01-hero.png", "02-detail-v2.png"]
    assert (tmp_path / "annotated" / "01-hero.png").exists()
