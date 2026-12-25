"""คลิกที่ไม่มีข้อมูลต้องแสดงว่าไม่มีข้อมูล ไม่ใช่ 0"""

import json
from datetime import datetime

from scripts import auto_tune
from scripts import weekly_report as wr
from scripts.analysis.fb_insights import build_row

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=wr.TZ)
HDR = "รหัสคลิก,เวลาคลิก,ภาค,Sub_id,อ้างอิง\n"


def _root(tmp_path, csv_rows: str | None):
    pkg = tmp_path / "output" / "published" / "2026-12-19_1200-x"
    pkg.mkdir(parents=True)
    (pkg / "post.json").write_text(json.dumps({"fb_scheduled": {"photos": "p1"}, "caption": "hook"}))
    (pkg / "product.json").write_text(json.dumps({"item_id": "11111111", "affiliate_sub_id": "STPPicks-X-11111111-FB20261219-A"}))
    if csv_rows is not None:
        (tmp_path / "click-reports").mkdir()
        (tmp_path / "click-reports" / "r.csv").write_text(HDR + csv_rows, encoding="utf-8")
    return tmp_path


def _md(root) -> str:
    assert wr.run(root=root, now=NOW) == 0
    return (root / "output" / "reports" / "weekly-2026-12-21.md").read_text(encoding="utf-8")


def test_stale_report_is_not_zero(tmp_path):
    root = _root(tmp_path, "c1,2026-12-09 10:00:00,TH,STPPicks-X-22222222-FB20261209,Facebook\n")
    md = _md(root)
    assert wr.NA in md
    assert "ข้อมูลล่าสุดถึง 09/12/2026" in md
    assert "**0 คลิก**" not in md
    posts = wr.load_posts(root, NOW, 7)
    wr.build(posts, [], {}, {}, {}, 7, NOW, coverage=wr.click_coverage(root / "click-reports"))
    assert posts[0]["clicks"] is None
    assert wr.NA in wr.notify_text(posts)


def test_no_report_at_all(tmp_path):
    assert "ไม่มีไฟล์ใน click-reports/" in _md(_root(tmp_path, None))


def test_covered_period_with_no_clicks_is_real_zero(tmp_path):
    rows = ("c1,2026-12-18 10:00:00,TH,x,Facebook\n" "c2,2026-12-20 10:00:00,TH,x,Facebook\n")
    md = _md(_root(tmp_path, rows))
    assert wr.NA not in md
    assert "0 (0)" in md


def test_auto_tune_skips_unknown_posts(tmp_path):
    root = _root(tmp_path, None)
    (root / "data").mkdir()
    (root / "data" / "fb_insights.json").write_text(json.dumps({"p1": {"views": 100}}))
    assert auto_tune.collect(root, NOW) == []


def test_lifetime_value_ignores_day_period():
    resp = {"data": [{"name": "m", "period": "lifetime", "values": [{"value": 5}]},
                     {"name": "m", "period": "day", "values": [{"value": 0}]}]}
    assert wr.lifetime_value(resp, "m") == 5


def test_missing_metric_is_none_not_zero():
    row = build_row({"id": "1", "created_time": "t"}, {}, {})
    assert row["link_clicks"] is None and row["reach"] is None and row["reactions"] is None
    row = build_row({"id": "1", "created_time": "t"}, {"post_clicks_by_type": {}}, {})
    assert row["link_clicks"] == 0


def test_fetch_records_fb_link_clicks(tmp_path):
    class R:
        content = b"x"
        def __init__(self, d): self.d = d
        def json(self): return self.d

    class S:
        def get(self, url, **kw):
            m = (kw.get("params") or {}).get("metric")
            if m == wr.CLICK_METRIC:
                return R({"data": [{"name": m, "period": "lifetime", "values": [{"value": {"link clicks": 3}}]}]})
            if (kw.get("params") or {}).get("fields") == "access_token":
                return R({"access_token": "PT"})
            return R({"error": {"message": "x"}})

    data = wr.fetch_insights([{"fb_id": "p1"}], tmp_path / "c.json", session=S(),
                             env={"FB_PAGE_ID": "9", "FB_PAGE_TOKEN": "PT"})
    assert data["p1"]["fb_link_clicks"] == 3
