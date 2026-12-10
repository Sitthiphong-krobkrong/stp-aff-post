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
