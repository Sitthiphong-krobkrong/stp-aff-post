import json
import struct
import zlib

from scripts import video_prompt as vp
from scripts.video_flow import master_prompt


def _png(path, w=720, h=1280):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)))


def _pack(tmp_path, ptype="gps_tracker", images=4, electric=False):
    pack = tmp_path / "2026-12-14_1200-hoco-gps"
    (pack / "annotated").mkdir(parents=True)
    (pack / "product.json").write_text(json.dumps({"product_name": "X", "product_type": ptype}), encoding="utf-8")
    (pack / "brief.json").write_text(json.dumps({
        "product": "white round tracker with silver ring",
        "is_electric": electric,
        "shots": {"hero": "on desk", "close_up": "ring detail", "wide_angle": "desk wide", "context": "hand holds it"},
    }), encoding="utf-8")
    for n in ("01-hero", "02-close-up", "03-wide-angle", "04-context")[:images]:
        _png(pack / "annotated" / f"{n}.png")
    return pack


def test_variant_a_verbatim_and_b_extends(tmp_path):
    md, a, b = vp.build(_pack(tmp_path))
    assert a == master_prompt()
    assert b.startswith(a) and "PRODUCT ADDENDUM" in b
    assert "white round tracker" in b and "Reference 4 (Context) shows: hand holds it" in b
    assert "Gadget & Desk Setup" in md and "Tier S" in md


def test_electric_cord_and_demo_negative(tmp_path):
    _, _, b = vp.build(_pack(tmp_path, electric=True))
    assert "power cord" in b
    _, _, b2 = vp.build(_pack(tmp_path / "x" if (tmp_path / "x").mkdir() is None else tmp_path, ptype="drain_unclogger"))
    assert "No spraying" in b2 or "functional demonstration" in b2


def test_warns_missing_image_and_tier_c(tmp_path):
    md, _, _ = vp.build(_pack(tmp_path, ptype="drain_unclogger", images=3))
    assert "ไม่พบ annotated/04-context.png" in md and "Tier C" in md


def test_write_outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(vp, "HANDOFF", tmp_path / "ho")
    r = vp.write(_pack(tmp_path))
    assert r["md"].exists() and r["a"].exists() and r["b"].exists()
    assert r["a"].read_text().strip() == master_prompt()


def test_packs_for_date(tmp_path):
    p = _pack(tmp_path)
    assert vp.packs_for_date("2026-12-14", [tmp_path]) == []
    (p / "video-candidate.md").write_text("x")
    assert vp.packs_for_date("2026-12-14", [tmp_path]) == [p]


def test_ba_reel_prompt_uses_text_free_start_end_and_direction(tmp_path, monkeypatch):
    import json

    from PIL import Image

    from scripts import video_prompt as vp
    monkeypatch.setattr(vp, "HANDOFF", tmp_path / "handoff")
    pk = tmp_path / "2026-12-25_1200-blind"
    (pk / "images").mkdir(parents=True)
    for n in ("1-problem", "2-product", "3-in-use", "4-result"):
        Image.new("RGB", (64, 64), (120, 120, 120)).save(pk / "images" / f"{n}.png")
    (pk / "product.json").write_text(json.dumps({"layout": "ba-v1"}))
    (pk / "brief.json").write_text(json.dumps({
        "product": "white PVC blind", "action_direction": "the blind descends DOWNWARD only",
        "shots": {"problem": "sunny window no blind", "in_use": "a hand pulls the chain", "result": "window fully covered"}}))
    out = vp.write(pk)
    text = out["md"].read_text(encoding="utf-8")
    assert out["md"].name == "reel-prompt.md"
    assert "DOWNWARD only" in text and "Start = 1-problem.png" in text
    assert "Do not demonstrate functionality" not in text and "annotated/ ห้าม" in text
