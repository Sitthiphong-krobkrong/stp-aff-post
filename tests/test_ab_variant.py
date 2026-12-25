from scripts.ab_variant import assign_variant, parse_variant, report


def test_alternate_and_sticky(tmp_path):
    sf = tmp_path / "s.json"
    got = [assign_variant(i, state_file=sf) for i in ("111", "222", "333", "444")]
    assert got == ["A", "B", "A", "B"]
    assert assign_variant("222", state_file=sf) == "B"


def test_parse_variant():
    assert parse_variant("STPPicks-Bin-41728392854-FB20261213-A") == "A"
    assert parse_variant("STPPicks-Bin-41728392854-FB20261213-B--") == "B"
    assert parse_variant("STPPicks-41728392854FB20261213---") is None
    assert parse_variant("STPPicks-Bin-41728392854-FB20261213---") is None


def test_report(tmp_path):
    (tmp_path / "r.csv").write_text(
        "รหัสคลิก,เวลา,ภาค,Sub_id\n"
        "c1,t,TH,STPPicks-Bin-41728392854-FB20261213-A\n"
        "c2,t,TH,STPPicks-Bin-41728392854-FB20261213-A\n"
        "c3,t,TH,STPPicks-Cup-51728392854-FB20261213-B\n"
        "c3,t,TH,STPPicks-Cup-51728392854-FB20261213-B\n"
        "c4,t,TH,STPPicks-24814615774FB20261208---\n",
        encoding="utf-8",
    )
    r = report(tmp_path)
    assert r["A"]["clicks"] == 2 and r["B"]["clicks"] == 1 and r["none"]["clicks"] == 1


def test_slot_variant_counterbalanced_daily(tmp_path):
    from datetime import date, timedelta

    from scripts.ab_variant import variant_for_slot
    d0 = date(2026, 12, 14)
    for n in range(6):
        d = d0 + timedelta(days=n)
        assert {variant_for_slot(d, 0), variant_for_slot(d, 1)} == {"A", "B"}  # วันเดียวกันมีครบทั้งคู่
    noon = [variant_for_slot(d0 + timedelta(days=n), 0) for n in range(4)]
    assert noon == ["A", "B", "A", "B"] or noon == ["B", "A", "B", "A"]  # 12:00 สลับรายวัน


def test_assign_with_slot_is_deterministic_and_recorded(tmp_path):
    from datetime import date
    sf = tmp_path / "s.json"
    v = assign_variant("111", day=date(2026, 12, 14), slot=0, state_file=sf)
    assert assign_variant("222", day=date(2026, 12, 14), slot=1, state_file=sf) != v
    assert assign_variant("111", state_file=sf) == v
