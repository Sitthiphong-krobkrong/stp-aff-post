import json

from scripts import auto_tune as t


def _posts(spec):
    """spec: {arm: [(clicks, views), ...]} -> posts โดย hook_type=arm, slot สลับ"""
    out = []
    for arm, rows in spec.items():
        for i, (c, v) in enumerate(rows):
            out.append({"folder": f"{arm}{i}", "slot": t.SLOTS[i % 2], "views": v, "clicks": c, "hook_type": arm})
    return out


def test_insufficient_data_no_winner():
    r = t.pick_winner(_posts({"a": [(1, 100)] * 3, "b": [(0, 100)] * 3}), "hook_type")
    assert r["winner"] is None and "ข้อมูลพอ" in r["reason"]


def test_clear_winner():
    posts = _posts({"a": [(4, 400)] * 8, "b": [(2, 400)] * 8})
    r = t.pick_winner(posts, "hook_type")
    assert r["winner"] == "a"


def test_close_arms_no_winner():
    posts = _posts({"a": [(3, 400)] * 8, "b": [(3, 400)] * 8})
    assert t.pick_winner(posts, "hook_type")["winner"] is None


def test_single_outlier_post_rejected():
    # a ชนะเพราะโพสต์เดียว (คลิก 30) ที่เหลือ 0
    a = [(30, 400)] + [(0, 400)] * 7
    b = [(2, 400)] * 8
    posts = _posts({"a": a, "b": b})
    r = t.pick_winner(posts, "hook_type")
    assert r["winner"] is None


def test_shift_weights_capped_and_floor():
    new = t.shift_weights({"a": 0.5, "b": 0.5}, "a")
    assert abs(sum(new.values()) - 1) < 1e-6
    assert new["a"] - 0.5 <= t.MAX_STEP + 1e-6
    # ซ้ำหลายรอบ b ต้องไม่ต่ำกว่า floor
    w = {"a": 0.5, "b": 0.5}
    for _ in range(20):
        w = t.shift_weights(w, "a")
    assert w["b"] >= t.EXPLORE_FLOOR - 1e-3 and w["a"] < 1.0


def test_apply_revert_roundtrip(tmp_path):
    act, pend, hist = tmp_path / "a.json", tmp_path / "p.json", tmp_path / "h.jsonl"
    act.write_text(json.dumps({"rev": 0, "hook_mix": {"a": 0.5, "b": 0.5}, "slot_best": None}))
    posts = _posts({"a": [(4, 400)] * 8, "b": [(2, 400)] * 8})
    prop = t.propose(posts, json.loads(act.read_text()))
    assert prop["changed"] and prop["hook_mix"]["a"] > 0.5
    t.save_pending(prop, pend)
    ok, _ = t.apply(pend, act, hist)
    assert ok and json.loads(act.read_text())["hook_mix"]["a"] > 0.5 and not pend.exists()
    ok, _ = t.revert(act, hist)
    back = json.loads(act.read_text())
    assert ok and back["hook_mix"] == {"a": 0.5, "b": 0.5} and back["rev"] == 2
    assert t.revert(act, hist)[0] is False  # ไม่มีอะไรให้ย้อนแล้ว


def test_stale_proposal_rejected(tmp_path):
    act, pend, hist = tmp_path / "a.json", tmp_path / "p.json", tmp_path / "h.jsonl"
    act.write_text(json.dumps({"rev": 3, "hook_mix": {"a": 0.5, "b": 0.5}}))
    t.save_pending({"base_rev": 1, "changed": True, "hook_mix": {"a": 1}, "slot_best": None, "id": "x"}, pend)
    ok, msg = t.apply(pend, act, hist)
    assert not ok and "เก่า" in msg


def test_no_change_cannot_apply(tmp_path):
    pend = tmp_path / "p.json"
    t.save_pending({"base_rev": 0, "changed": False}, pend)
    assert t.apply(pend, tmp_path / "a.json", tmp_path / "h.jsonl")[0] is False


def test_hook_plan_deterministic_and_exploring():
    act = {"hook_mix": {"a": 0.8, "b": 0.2}, "slot_best": "21:00"}
    assert t.hook_plan(2, 100, act) == t.hook_plan(2, 100, act)
    seen = {x for d in range(200) for x in t.hook_plan(2, d, act)}
    assert seen == {"a", "b"}  # exploration: b ยังออก
    assert t.hook_plan(2, 1, {}) == []


def test_slot_winner_sets_slot_best():
    posts = []
    for i in range(8):
        posts.append({"folder": f"x{i}", "slot": "21:00", "views": 400, "clicks": 4, "hook_type": "a"})
        posts.append({"folder": f"y{i}", "slot": "12:00", "views": 400, "clicks": 2, "hook_type": "b"})
    prop = t.propose(posts, {"rev": 0, "hook_mix": {}, "slot_best": None})
    assert prop["slot_best"] == "21:00"
