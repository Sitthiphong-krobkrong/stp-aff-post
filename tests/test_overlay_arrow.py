"""
Unit tests สำหรับ geometry ของลูกศร callout: ความยาวเส้น, หัวสัดส่วน, ด้านโค้ง, ข้อความไม่ทับ avoid, fail เมื่อไม่มีที่วาง
"""

import json
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import callout_sets, overlay
from scripts.overlay import CalloutPlacementError

W = 800


@pytest.fixture
def font():
    return overlay._find_arrow_font(int(W * 0.056))


def _flat(size=(W, W)):
    return Image.new("RGB", size, (120, 120, 120))


def _plan(font, cx, cy, tx, ty, text="ทดสอบ\nข้อความ", bend=1, avoid=None):
    lay = overlay._text_layout(text, font, W, W, cx, cy)
    return overlay.plan_arrow(lay["x"], lay["y"], lay["box_w"], lay["total_h"], lay["line_h"], tx, ty, W, W, bend, avoid)


def test_auto_place_keeps_shaft_within_min_max_and_clear_of_avoid(font):
    img = _flat()
    tx, ty = 560, 520
    avoid = [(440, 400, 700, 640)]
    cx, cy = overlay.auto_place_text(img, "ทดสอบ\nข้อความ", tx, ty, font, avoid)
    lay = overlay._text_layout("ทดสอบ\nข้อความ", font, W, W, cx, cy)
    rect = (cx - lay["box_w"] / 2, cy - lay["total_h"] / 2, cx + lay["box_w"] / 2, cy + lay["total_h"] / 2)
    assert not overlay._rect_hits(rect, avoid)
    plan = _plan(font, cx, cy, tx, ty, avoid=avoid)
    assert plan["problems"] == []
    assert overlay.ARROW_MIN * W - 4 <= plan["length"] <= overlay.ARROW_MAX * W + 4


def test_head_is_proportional_to_short_shaft(font):
    short = _plan(font, 200, 200, 330, 330)
    long_ = _plan(font, 200, 200, 600, 600)
    assert short["head"] <= short["length"] * 0.4 + 1e-6
    assert long_["head"] >= short["head"]
    assert long_["head"] <= overlay._text_layout("ทดสอบ\nข้อความ", font, W, W, 0, 0)["line_h"] * 0.55 + 1e-6


def test_stub_arrow_is_flagged_too_short(font):
    # กล่องข้อความชิด target: เส้นสั้นจนเหลือแต่หัว
    plan = _plan(font, 300, 300, 300, 420)
    assert "arrow_too_short" in plan["problems"]


def test_very_long_arrow_is_flagged(font):
    plan = _plan(font, 150, 120, 700, 700)
    assert "arrow_too_long" in plan["problems"]


def test_bend_flips_to_the_clear_side(font):
    # ชิดขอบบน โค้งขึ้น (bend=-1) จะออกนอกรูป -> ต้องเลือกโค้งลง
    plan = _plan(font, 150, 30, 700, 30, bend=-1)
    assert plan["bend_dir"] == 1
    assert "arrow_out_of_image" not in plan["problems"]


def test_bend_avoids_product_when_other_side_is_clear(font):
    avoid = [(300, 300, 560, 392)]   # สินค้าอยู่เหนือเส้นตรง (โค้งขึ้นจะทับ)
    up = _plan(font, 150, 400, 700, 400, bend=-1, avoid=avoid)
    down = _plan(font, 150, 400, 700, 400, bend=1, avoid=avoid)
    assert up["bend_dir"] == down["bend_dir"] == 1


def test_lint_reports_text_overlapping_avoid_and_short_arrow(font):
    c = {"text": "ทดสอบ", "x": 0.4, "y": 0.4, "tx": 0.5, "ty": 0.5}
    probs = overlay.lint_arrow_callout(c, W, W, font, avoid=[(300, 300, 500, 500)])
    assert "text_overlaps_avoid" in probs
    assert "arrow_too_short" in probs


def test_auto_place_raises_clear_error_when_no_room(font):
    img = _flat()
    # avoid ครอบเกือบทั้งรูป เหลือแต่ขอบแคบที่กล่องข้อความไม่พอ
    with pytest.raises(CalloutPlacementError) as e:
        overlay.auto_place_text(img, "ทดสอบ\nข้อความ", 400, 400, font, [(0, 0, W, W)])
    assert "ทดสอบ" in str(e.value)


def test_overlay_callouts_rejects_manual_stub_arrow(tmp_path):
    src = tmp_path / "a.png"
    _flat((600, 600)).save(src)
    bad = {"text": "จุดนี้", "style": "arrow", "x": 0.5, "y": 0.5, "tx": 0.5, "ty": 0.62}
    with pytest.raises(CalloutPlacementError):
        overlay.overlay_callouts(src, [bad], tmp_path / "o.png")
    assert overlay.overlay_callouts(src, [{**bad, "lint": False}], tmp_path / "o2.png").exists()


def test_overlay_callouts_rejects_manual_text_on_avoid_box(tmp_path):
    src = tmp_path / "a.png"
    _flat((600, 600)).save(src)
    c = {"text": "จุดนี้", "style": "arrow", "x": 0.25, "y": 0.25, "tx": 0.6, "ty": 0.6,
         "avoid": [[0.1, 0.1, 0.4, 0.4]]}
    with pytest.raises(CalloutPlacementError) as e:
        overlay.overlay_callouts(src, [c], tmp_path / "o.png")
    assert "text_overlaps_avoid" in str(e.value)


def test_overlay_callouts_auto_with_avoid_draws(tmp_path):
    src = tmp_path / "a.png"
    _flat((600, 600)).save(src)
    c = {"text": "จุดนี้", "style": "arrow", "tx": 0.6, "ty": 0.6, "auto": True, "avoid": [[0.45, 0.45, 0.8, 0.8]]}
    out = overlay.overlay_callouts(src, [c], tmp_path / "o.png")
    assert Image.open(out).size == (600, 600)


# ---- callout_sets: ไม่มีที่วางต้องรายงาน error ไม่ใช่ crash/วาดมั่ว ----

NAMES = ("1-problem.png", "2-product.png", "3-in-use.png", "4-result.png")
SCORE = {k: True for k in "01234"}


def _pack(d: Path) -> Path:
    (d / "product.json").write_text(json.dumps({"layout": "ba-v1"}), encoding="utf-8")
    gen = d / "images"
    gen.mkdir()
    for i, n in enumerate(NAMES):
        img = Image.new("RGB", (640, 640), (120, 130, 140))
        if i:
            ImageDraw.Draw(img).rectangle((200, 200, 440, 440), fill=(30, 20, 10))
        img.save(gen / n)
    return d


def _options(avoid):
    hook = "แดดบ่ายส่องโดนทีวีกับโซฟาทุกวัน"
    out = {"recommended": "A", "recommended_reason": "x"}
    for k in "ABC":
        out[k] = {"hook": hook, "rule0": "แดดส่อง > มู่ลี่ปรับใบ > แดดหาย", "score": dict(SCORE)}
        for i, n in enumerate(NAMES):
            out[k][n] = {"text": f"{k}ภาพ{i}\nมู่ลี่ไม้ลาย", "target": [0.5, 0.5], "avoid": avoid}
    return out


def test_callout_sets_report_no_room_instead_of_drawing(tmp_path):
    pkg = _pack(tmp_path)
    (pkg / callout_sets.OPTIONS).write_text(json.dumps(_options([[0, 0, 1, 1]]), ensure_ascii=False), encoding="utf-8")
    res = callout_sets.make_options_preview(pkg)
    assert not res["A"]["ok"]
    assert any("วางข้อความ" in e for e in res["A"]["errors"])
    ap = callout_sets.apply_set(pkg, "A")
    assert ap["ok"] is False
    assert any("วางข้อความ" in e for e in ap["errors"])
    assert not (pkg / "annotated").exists()


def test_font_scale_shrinks_text_so_crowded_image_fits(tmp_path):
    src = tmp_path / "a.png"
    _flat((800, 800)).save(src)
    c = {"text": "ที่คว่ำจาน มีถาดรองน้ำ", "style": "arrow", "tx": 0.5, "ty": 0.5, "auto": True,
         "avoid": [[0.0, 0.0, 1.0, 0.80]]}
    assert overlay.overlay_callouts(src, [{**c, "font_scale": 0.6}], tmp_path / "o2.png").exists()
