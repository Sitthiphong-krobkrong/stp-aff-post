from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import build_pack as bp

NAMES = ["1-problem.png", "2-product.png", "3-in-use.png", "4-result.png"]


@pytest.fixture
def env(tmp_path, monkeypatch):
    """pack ปลอม + fake ทุกขั้นที่แตะรูป/Codex; ไม่มี network"""
    pack = tmp_path / "2026-12-30_1200-demo"
    (pack / "images").mkdir(parents=True)
    (pack / "post.json").write_text(json.dumps({"image_callouts": {}}), encoding="utf-8")
    calls: list[str] = []
    monkeypatch.setattr(bp, "gen_dir", lambda p: p / "images")
    monkeypatch.setattr(bp, "image_names", lambda p: NAMES)
    monkeypatch.setattr(bp.caption_lint, "lint_package", lambda p, sync=False: {"ok": True, "errors": []})
    monkeypatch.setattr(bp.auto_gen, "stage_pre_qa", lambda ps, regen=None: (ps, []))
    monkeypatch.setattr(bp.callout_lint, "_load_callouts", lambda p: {n: [{"text": "x"}] for n in NAMES})
    monkeypatch.setattr(bp.callout_lint, "lint_package", lambda p: {"ok": True, "errors": []})

    def fake_overlay(p, callouts):
        (p / "annotated").mkdir(exist_ok=True)
        for n in NAMES:
            (p / "annotated" / n).write_bytes(b"x")

    monkeypatch.setattr(bp.overlay, "overlay_package", fake_overlay)
    monkeypatch.setattr(bp.fb_post, "check_posting_rules", lambda p: [])
    monkeypatch.setattr(bp.fb_post, "photo_plan", lambda *a: calls.append("plan"))
    for live in ("run_photos", "run_reel", "resolve_page_token"):
        monkeypatch.setattr(bp.fb_post, live, lambda *a, **k: pytest.fail("ห้ามแตะ FB จริง"))
    monkeypatch.setattr(bp.gen_images, "run_codex", lambda prompts, **k: pytest.fail("ห้ามเรียก Codex"))
    monkeypatch.setattr(bp.review_sheet, "build_sheet", lambda packs, out, **k: out)
    return pack, calls, tmp_path


def _fill(pack: Path) -> None:
    for n in NAMES:
        (pack / "images" / n).write_bytes(b"x")


def test_pass_runs_dry_run_and_builds_sheet(env):
    pack, calls, tmp = env
    _fill(pack)
    res = bp.build([pack], sheet=tmp / "s.jpg")
    assert res["packs"] == {pack: ""}
    assert res["sheet"] == tmp / "s.jpg"
    assert calls == ["plan"]


def test_no_gen_missing_images_fails_without_codex(env):
    pack, calls, tmp = env
    res = bp.build([pack], use_gen=False, sheet=tmp / "s.jpg")
    assert "รูปไม่ครบ" in res["packs"][pack]
    assert res["sheet"] is None and calls == []


def test_caption_fail_stops_before_gen(env, monkeypatch):
    pack, _, tmp = env
    monkeypatch.setattr(bp.caption_lint, "lint_package", lambda p, sync=False: {"ok": False, "errors": ["cta"]})
    res = bp.build([pack], sheet=tmp / "s.jpg")
    assert res["packs"][pack] == "caption: cta"


def test_scheduled_pack_is_not_touched(env, monkeypatch):
    pack, _calls, tmp = env
    (pack / "post.json").write_text(json.dumps({"fb_scheduled": {"photos": "123"}}), encoding="utf-8")
    monkeypatch.setattr(bp.caption_lint, "lint_package", lambda *a, **k: pytest.fail("ห้ามแตะ"))
    res = bp.build([pack], sheet=tmp / "s.jpg")
    assert "ตั้งเวลาแล้ว" in res["packs"][pack]


def test_refusal_reported_and_no_regen(env, monkeypatch):
    pack, _, tmp = env
    seen: list[int] = []
    monkeypatch.setattr(bp.gen_images, "build_all_prompts", lambda h, resume=False: [])

    def refused(prompts, **k):
        seen.append(1)
        return [{"exists": False, "codex_exit": "aborted_refusal"}]

    monkeypatch.setattr(bp.gen_images, "run_codex", refused)
    res = bp.build([pack], sheet=tmp / "s.jpg")
    assert "aborted_refusal" in res["packs"][pack] and seen == [1]


def test_report_is_capped(env):
    packs = {Path(f"p{i}"): ("x" * 500 if i % 2 else "") for i in range(40)}
    lines = bp.report({"packs": packs, "sheet": None}, Path("a.log"))
    assert len(lines) <= bp.MAX_LINES
    assert all(len(line) < 250 for line in lines)


def test_pre_qa_fail_stops_without_regen_and_shows_images(env, monkeypatch):
    pack, calls, tmp = env
    _fill(pack)

    def flagged(ps, regen=None):
        assert regen is None
        (pack / "pre-qa.json").write_text(json.dumps({"flags": [{"image": "3-in-use.png", "code": "room"}]}))
        return [], ps

    monkeypatch.setattr(bp.auto_gen, "stage_pre_qa", flagged)
    res = bp.build([pack], sheet=tmp / "s.jpg")
    assert res["packs"][pack] == "pre-qa: 3-in-use.png=room"
    assert res["check_sheet"] == tmp / "s-preqa.jpg" and res["sheet"] is None and calls == []
    assert any("s-preqa.jpg" in line for line in bp.report(res, Path("a.log")))
