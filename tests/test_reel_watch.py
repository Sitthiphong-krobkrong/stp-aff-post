"""reel_watch: match pack, slot ว่างถัดไป, flow need_link / ready / scheduled (mock ffmpeg/FB)"""
import json
import os
import time
from datetime import date, datetime
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

import pytest

from scripts import reel_watch as rw

TZ = ZoneInfo("Asia/Bangkok")
INFO_OK = {"w": 720, "h": 1280, "codec": "h264", "duration": 10.1, "size": 1_500_000}
LINK = "https://s.shopee.co.th/PHOTO"
VLINK = "https://s.shopee.co.th/VIDEO"
CAPTION = ("ขวดสกินแคร์วางเรียงบนอ่างจนแน่นไปหมด\n\nชั้นวางติดผนัง 3 ชั้น\nไม่ต้องเจาะกำแพง ติดแล้วโล่งขึ้นเยอะ\n\n"
           "#STPPicks #ShopeeAffiliate #ชั้นวางของ\n" + f"พิกัดสินค้า: {LINK}")


def make_pack(root: Path, name="2026-12-17_2100-wall-shelf", ptype="wall_shelf", item="25953651073",
              vlink=None, recommended=True, reel_id=None) -> Path:
    pk = root / "scheduled" / name
    pk.mkdir(parents=True)
    prod = {"item_id": item, "name": "ชั้นวางของติดผนัง", "product_type": ptype, "shop_id": "446060098",
            "affiliate_link": LINK, "target_post_date": name[:10], "video_recommended": recommended,
            "sub_id": f"STPPicks-WallShelf-{item}-FB20261217-A"}
    if vlink:
        prod.update(video_affiliate_link=vlink, video_sub_id=f"STPPicks-WallShelf-{item}-FB20261217-V")
    (pk / "product.json").write_text(json.dumps(prod, ensure_ascii=False), encoding="utf-8")
    post = {"caption": CAPTION, "affiliate_link": LINK}
    if reel_id:
        post["fb_scheduled"] = {"reel": reel_id}
    (pk / "post.json").write_text(json.dumps(post, ensure_ascii=False), encoding="utf-8")
    return pk


def make_clip(folder: Path, name="wall-shelf.mp4") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / name
    p.write_bytes(b"x" * 100)
    old = time.time() - 600
    os.utime(p, (old, old))
    return p


def test_match_by_filename_and_single_candidate(tmp_path):
    a = make_pack(tmp_path, "2026-12-17_2100-wall-shelf", "wall_shelf", "25953651073")
    b = make_pack(tmp_path, "2026-12-18_1200-curtain-rod", "curtain_rod", "42308983432", recommended=False)
    packs = [a, b]
    today = date(2026, 12, 12)
    assert rw.match_pack(Path("Wall_Shelf-v2.mp4"), packs, today) == (a, "name")
    assert rw.match_pack(Path("25953651073.mp4"), packs, today) == (a, "name")
    # ชื่อไม่เกี่ยว แต่มี candidate recommended ตัวเดียว
    assert rw.match_pack(Path("clip-final.mp4"), packs, today) == (a, "single_candidate")
    # ไม่เดาเมื่อมี candidate มากกว่า 1
    c = make_pack(tmp_path, "2026-12-19_2100-lamp", "lamp", "11111111111")
    assert rw.match_pack(Path("clip-final.mp4"), packs + [c], today) == (None, "none")


def test_next_free_slot_skips_taken_and_past():
    now = datetime(2026, 12, 17, 21, 50, tzinfo=TZ)
    # 22:00 วันนี้ห่างน้อยกว่า lead 15 นาที -> วันถัดไป
    assert rw.next_free_slot(date(2026, 12, 17), set(), now) == date(2026, 12, 18)
    assert rw.next_free_slot(date(2026, 12, 18), {date(2026, 12, 18)}, now) == date(2026, 12, 19)
    # pack วันอนาคตไกล = วันของ pack
    assert rw.next_free_slot(date(2026, 12, 25), set(), now) == date(2026, 12, 25)


def test_reel_days_taken_prefers_fb_reel_date(tmp_path):
    pk = make_pack(tmp_path, reel_id="123")
    post = json.loads((pk / "post.json").read_text(encoding="utf-8"))
    post["fb_reel_date"] = "2026-12-19"
    (pk / "post.json").write_text(json.dumps(post), encoding="utf-8")
    assert rw.reel_days_taken([pk]) == {date(2026, 12, 19)}


@pytest.fixture
def env(tmp_path, monkeypatch):
    root = tmp_path / "output"
    folder = tmp_path / "video-aff"
    sent = []
    class _FrozenDT(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW

    monkeypatch.setattr(rw, "datetime", _FrozenDT)   # ตรึงเวลา กัน test ผูกกับวันที่จริง
    monkeypatch.setattr(rw, "probe", lambda p: INFO_OK)
    monkeypatch.setattr(rw, "transcode", lambda s, d: (d.parent.mkdir(parents=True, exist_ok=True), d.write_bytes(b"hq")))
    monkeypatch.setattr(rw, "send", lambda t, m: sent.append((t, m)))
    monkeypatch.setattr(rw, "make_link_snippet", lambda: "pbcopy < output/.handoff/links-snippet-video-X.js")
    return root, folder, sent


NOW = datetime(2026, 12, 12, 10, 0, tzinfo=TZ)


def test_no_video_link_blocks_posting_and_notifies_commands(env, monkeypatch):
    root, folder, sent = env
    pk = make_pack(root)
    make_clip(folder)
    fb = mock.Mock()
    monkeypatch.setattr(rw, "run_fb", fb)
    summary = rw.run(folder, root, live=True, dry=False)
    assert summary["results"]["wall-shelf.mp4"] == "need_link"
    fb.assert_not_called()
    assert (pk / "video.mp4").exists()
    assert (root / "shopee-video" / "2026-12-17-wall-shelf.shopee.txt").exists()
    assert not (root / "shopee-video" / "2026-12-17-wall-shelf.facebook.txt").exists()
    assert json.loads((pk / "product.json").read_text(encoding="utf-8"))["reel_planned"] is True
    assert len(sent) == 1 and "pbcopy <" in sent[0][1] and "offer_apply.py" in sent[0][1]
    rw.run(folder, root, live=True, dry=False)   # รอบถัดไปไม่แจ้งซ้ำ
    assert len(sent) == 1


def test_link_arrives_later_then_dry_run_then_live(env, monkeypatch):
    root, folder, sent = env
    pk = make_pack(root)
    make_clip(folder)
    calls = []
    monkeypatch.setattr(rw, "run_fb", lambda pack, video, day, live: calls.append((day, live)) or {"ok": True})
    rw.run(folder, root, live=False, dry=False)
    assert not calls   # ยังไม่มี -V
    prod = json.loads((pk / "product.json").read_text(encoding="utf-8"))
    prod.update(video_affiliate_link=VLINK, video_sub_id="STPPicks-WallShelf-25953651073-FB20261217-V")
    (pk / "product.json").write_text(json.dumps(prod), encoding="utf-8")
    monkeypatch.setattr(rw, "next_free_slot", lambda pd, taken, now=None: date(2026, 12, 17))
    s = rw.run(folder, root, live=False, dry=False)
    assert s["results"]["wall-shelf.mp4"] == "ready" and calls == [(date(2026, 12, 17), False)]
    fb_txt = (root / "shopee-video" / "2026-12-17-wall-shelf.facebook.txt").read_text(encoding="utf-8")
    assert VLINK in fb_txt and LINK not in fb_txt
    s = rw.run(folder, root, live=True, dry=False)
    assert s["results"]["wall-shelf.mp4"] == "scheduled" and calls[-1] == (date(2026, 12, 17), True)
    assert json.loads((pk / "post.json").read_text(encoding="utf-8"))["fb_reel_date"] == "2026-12-17"
    assert any("ปักตะกร้า" in m for _, m in sent)
    n = len(calls)
    rw.run(folder, root, live=True, dry=False)   # terminal: ไม่ยิงซ้ำ
    assert len(calls) == n


def test_bad_video_is_rejected_once(env, monkeypatch):
    root, folder, sent = env
    make_pack(root)
    make_clip(folder)
    monkeypatch.setattr(rw, "probe", lambda p: dict(INFO_OK, w=1920, h=1080))
    s = rw.run(folder, root, live=True, dry=False)
    assert s["results"]["wall-shelf.mp4"] == "rejected"
    rw.run(folder, root, live=True, dry=False)
    assert len(sent) == 1


def test_unstable_file_is_skipped(env):
    root, folder, _ = env
    make_pack(root)
    p = make_clip(folder)
    os.utime(p, None)   # เพิ่งแก้ = ยังคัดลอกอยู่
    s = rw.run(folder, root, live=True, dry=False)
    assert s["seen"] == 0 and s["unstable"] == 1


def test_pack_with_existing_reel_is_duplicate(env, monkeypatch):
    root, folder, _ = env
    make_pack(root, reel_id="999")
    make_clip(folder)
    fb = mock.Mock()
    monkeypatch.setattr(rw, "run_fb", fb)
    s = rw.run(folder, root, live=True, dry=False)
    assert s["results"]["wall-shelf.mp4"] == "duplicate"
    fb.assert_not_called()


def test_fb_failure_retries_then_gives_up(env, monkeypatch):
    root, folder, _ = env
    pk = make_pack(root, vlink=VLINK)
    make_clip(folder)
    monkeypatch.setattr(rw, "run_fb", lambda *a: {"ok": False, "error": "boom"})
    states = [rw.run(folder, root, live=True, dry=False)["results"]["wall-shelf.mp4"] for _ in range(4)]
    assert states == ["retry", "retry", "failed", "failed"]
    assert pk.exists()


def test_reel_date_override_in_fb_post(tmp_path):
    from scripts.fb_post import package_time
    got = package_time(Path("2026-12-17_2100-wall-shelf"), "22:00", "2026-12-19")
    assert got.isoformat() == "2026-12-19T22:00:00+07:00"


def test_video_link_snippet_includes_reel_planned(tmp_path):
    from scripts.offer_snippet import video_packs_needing_link
    pk = tmp_path / "scheduled" / "2026-12-17_2100-wall-shelf"
    pk.mkdir(parents=True)
    (pk / "product.json").write_text(json.dumps({
        "item_id": "25953651073", "shop_id": "446060098", "product_type": "wall_shelf",
        "target_post_date": "2026-12-17", "reel_planned": True}), encoding="utf-8")
    with mock.patch("scripts.ab_variant.assign_variant", return_value="A"):
        got = video_packs_needing_link(tmp_path, within_days=30, today=date(2026, 12, 12))
    assert got and got[0][4] == "V"
