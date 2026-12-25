"""ด่านก่อน gen รูป (STP OK คำ) และก่อนโพสต์จริง (QA รูป + สต็อก)"""

import json
import sys
from datetime import datetime, timedelta
from unittest import mock

import pytest
from offer_fixture import valid_product

from scripts import fb_post, gen_images
from scripts import release_gate as rg
from scripts.pack_layout import image_names

LINES = ["แดดส่องเข้าห้อง", "ม่านกันแสง", "ดึงปิดง่าย", "นอนต่อได้"]


def _pack(tmp_path, *, checked_hours_ago=1, in_stock=True):
    pack = tmp_path / "2026-12-30_1200-x"
    (pack / "annotated").mkdir(parents=True)
    checked = datetime.now(rg.TZ) - timedelta(hours=checked_hours_ago)
    (pack / "product.json").write_text(json.dumps({"item_id": "1", "offer_live_check": {
        "item_id": "1", "in_stock": in_stock, "checked_at": checked.isoformat()}}))
    for n in image_names(pack):
        (pack / "annotated" / n).write_bytes(n.encode())
    return pack


def test_photos_blocked_until_images_approved_and_unchanged(tmp_path):
    pack = _pack(tmp_path)
    assert "approve-images" in rg.live_blockers(pack, "photos")[0]
    rg.approve_images(pack)
    assert rg.live_blockers(pack, "photos") == []
    first = image_names(pack)[0]
    (pack / "annotated" / first).write_bytes(b"changed")
    assert first in rg.live_blockers(pack, "photos")[0]


def test_stale_stock_blocks_and_can_be_overridden(tmp_path):
    pack = _pack(tmp_path, checked_hours_ago=30)
    assert "เก่ากว่า" in rg.stock_problem(pack)
    assert rg.stock_problem(pack, accept_stale=True) == ""


def test_out_of_stock_cannot_be_overridden(tmp_path):
    assert "ข้ามไม่ได้" in rg.stock_problem(_pack(tmp_path, in_stock=False), accept_stale=True)


def test_missing_stock_evidence_blocks(tmp_path):
    pack = _pack(tmp_path)
    (pack / "product.json").write_text(json.dumps({"item_id": "1"}))
    assert rg.stock_problem(pack)


def test_words_required_and_bound_to_hook(tmp_path):
    with pytest.raises(ValueError):
        rg.approve_words(tmp_path, LINES[:3])
    assert rg.words_problem(tmp_path)
    (tmp_path / "brief.json").write_text(json.dumps({"hook": LINES[0]}))
    with pytest.raises(ValueError):
        rg.approve_words(tmp_path, ["คนละเรื่อง"] + LINES[1:])
    rg.approve_words(tmp_path, LINES)
    assert rg.words_problem(tmp_path) == ""
    (tmp_path / "brief.json").write_text(json.dumps({"hook": "hook ใหม่"}))
    assert "OK ใหม่" in rg.words_problem(tmp_path)


def test_gen_refused_without_words(tmp_path):
    (tmp_path / "product.json").write_text(json.dumps(valid_product("111222333")), encoding="utf-8")
    body = "".join(f"### {n}\n\n```text\np\n```\n\n" for n in gen_images.CANONICAL_NAMES)
    (tmp_path / "image-generation.md").write_text("# B\n\n## Final prompts\n\n" + body, encoding="utf-8")
    out = gen_images.build_all_prompts({"products": [{"item_id": "111222333", "output_dir": str(tmp_path)}]})
    assert [p["error"] for p in out] == ["words_not_ok"]
    assert gen_images.run_codex(out, runner=mock.Mock(side_effect=AssertionError)) == []


def test_fb_post_live_stops_before_any_request(tmp_path, capsys):
    pack = _pack(tmp_path)
    plan = {"uploads": [], "feed": {"url": "u", "data": {}}, "scheduled_publish_time": 0}
    with mock.patch.object(sys, "argv", ["fb_post.py", "photos", "--package", str(pack), "--live"]), \
            mock.patch.object(fb_post, "load_env", return_value={"FB_PAGE_ID": "P", "FB_PAGE_TOKEN": "T"}), \
            mock.patch.object(fb_post, "photo_plan", return_value=plan), \
            mock.patch.object(fb_post, "check_posting_rules", return_value=[]), \
            mock.patch("requests.Session", side_effect=AssertionError("ห้ามใช้ network")):
        assert fb_post.main() == 1
    assert "approve-images" in capsys.readouterr().out
