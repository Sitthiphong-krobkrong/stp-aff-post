import json
from datetime import datetime
from zoneinfo import ZoneInfo

from scripts import dashboard_sync as ds

TZ = ZoneInfo("Asia/Bangkok")
NOW = datetime(2026, 12, 11, 8, 0, tzinfo=TZ)
SECRET = "EAAB" + "x" * 40
LINK = "https://s.shopee.co.th/abc123"


def _pkg(root, d, name, item, sub, status_dir="scheduled", fb="999_111"):
    p = root / "output" / status_dir / name
    p.mkdir(parents=True)
    (p / "product.json").write_text(json.dumps({
        "item_id": item, "name": "พัดลม " + LINK, "affiliate_sub_id": sub,
        "affiliate_url": LINK, "fb_token": SECRET}), encoding="utf-8")
    (p / "post.json").write_text(json.dumps({
        "caption": f"ร้อนจัด {SECRET}\nพิกัด : {LINK}", "fb_scheduled": {"photos": fb}}), encoding="utf-8")


def _setup(tmp_path):
    _pkg(tmp_path, "", "2026-12-10_1200-fan", "11111111", "stp-11111111-fb-A", "published")
    _pkg(tmp_path, "", "2026-12-12_2100-mop", "22222222", "stp-22222222-fb-B", fb="999_222")
    (tmp_path / "click-reports").mkdir()
    (tmp_path / "click-reports" / "r.csv").write_text(
        "id,time,Sub_id,Referrer\n1,2026-12-10 13:00:00,stp-11111111-fb-A,Facebook\n"
        "2,2026-12-10 09:00:00,stp-11111111-fb-A,Facebook\n3,2026-12-10 14:00:00,stp-11111111-fb-A,Other\n", encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "fb_insights.json").write_text(json.dumps({"999_111": {"views": 120, "reactions": 7, "access_token": SECRET}}))
    (tmp_path / "output" / "logs").mkdir(parents=True)
    (tmp_path / "output" / "logs" / "last_run.json").write_text(json.dumps({
        "check-ready": "2026-12-11T07:00:00+07:00", "mark-published": "2026-12-08T07:00:00+07:00"}))


def test_snapshot_has_no_secrets_or_links(tmp_path):
    _setup(tmp_path)
    snap = ds.build_snapshot(tmp_path, NOW)
    blob = json.dumps(snap, ensure_ascii=False)
    assert SECRET not in blob and "shopee" not in blob and "http" not in blob
    assert "999_111" not in blob  # fb post id ไม่ออกไป


def test_posts_status_and_click_split(tmp_path):
    _setup(tmp_path)
    posts = {p["item_id"]: p for p in ds.build_snapshot(tmp_path, NOW)["posts"]}
    fan, mop = posts["11111111"], posts["22222222"]
    assert fan["status"] == "published" and mop["status"] == "scheduled"
    assert fan["variant"] == "A" and mop["variant"] == "B"
    assert fan["clicks_total"] == 3 and fan["clicks_real"] == 1  # 1 FB หลังโพสต์, 1 ก่อนโพสต์, 1 referrer อื่น
    assert fan["views"] == 120 and mop["views"] is None


def test_self_click_range_excluded(tmp_path):
    _setup(tmp_path)
    (tmp_path / "data" / "self_clicks.json").write_text(json.dumps(
        {"ranges": [{"start": "2026-12-10 12:30", "end": "2026-12-10 13:30", "note": "x"}]}))
    snap = ds.build_snapshot(tmp_path, NOW)
    assert snap["click_kinds"]["self"] == 1 and snap["click_kinds"]["real"] == 0


def test_jobs_health(tmp_path):
    _setup(tmp_path)
    jobs = {j["job"]: j for j in ds.build_snapshot(tmp_path, NOW)["jobs"]}
    assert jobs["check-ready"]["ok"] and not jobs["mark-published"]["ok"] and not jobs["daily-report"]["ok"]


def test_empty_repo_does_not_crash(tmp_path):
    snap = ds.build_snapshot(tmp_path, NOW)
    assert snap["posts"] == [] and len(snap["jobs"]) == len(ds.JOBS)


def test_post_snapshot_sends_bearer_only_to_api_sync():
    seen = {}

    class R:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): pass

    def opener(req, timeout):
        seen["url"], seen["auth"] = req.full_url, req.get_header("Authorization")
        return R()

    assert ds.post_snapshot("https://x.workers.dev/", "tok", {"posts": []}, opener) == 200
    assert seen == {"url": "https://x.workers.dev/api/sync", "auth": "Bearer tok"}


def test_scrub():
    assert ds.scrub(f"a {LINK} b /Users/stp/x {SECRET}") == "a b"


def test_insights_hooks_ab_tune_no_secrets(tmp_path):
    _setup(tmp_path)
    (tmp_path / "data" / "tune_pending.json").write_text(json.dumps({
        "id": "abc12345", "changed": True, "hook_mix": {"question": 0.6, "other": 0.4}, "slot_best": "21:00",
        "evidence": {"hook": {"reason": "question ชนะ " + LINK}, "slot": {"reason": "ยังไม่ชัด"}}, "fb_token": SECRET}))
    ins = ds.build_snapshot(tmp_path, NOW)["insights"]
    blob = json.dumps(ins, ensure_ascii=False)
    assert SECRET not in blob and "shopee" not in blob and "http" not in blob
    ab = {r["arm"]: r for r in ins["ab"]}
    assert set(ab) == {"A"}  # B ยังไม่ publish
    assert ab["A"]["views"] == 120 and ab["A"]["clicks"] == 1 and ab["A"]["enough"] is False
    assert ins["tune"]["pending"]["changed"] is True and ins["tune"]["pending"]["slot_best"] == "21:00"
    assert len(ins["recent"]) == 1 and ins["hooks"][0]["posts"] == 1


def test_arm_rows_p_best_and_missing_views():
    posts = [
        {"variant": "A", "views": 1000, "clicks_real": 30}, {"variant": "B", "views": 1000, "clicks_real": 2},
        {"variant": "B", "views": None, "clicks_real": 5},
    ]
    rows = {r["arm"]: r for r in ds._arm_rows(ds._arms(posts, "variant"))}
    assert rows["A"]["p_best"] > 0.9 and rows["B"]["views"] == 1000 and rows["B"]["clicks"] == 2
    assert rows["B"]["clicks_all"] == 7 and rows["B"]["posts_with_views"] == 1


def test_uncovered_posts_have_no_click_data_not_zero(tmp_path):
    _setup(tmp_path)  # click report มีถึง 10 ธ.ค.
    _pkg(tmp_path, "", "2026-12-12_1200-lamp", "33333333", "stp-33333333-fb-B", "published", fb="999_333")
    (tmp_path / "data" / "fb_insights.json").write_text(json.dumps({"999_111": {"views": 120}, "999_333": {"views": 500}}))
    snap = ds.build_snapshot(tmp_path, datetime(2026, 12, 13, 8, 0, tzinfo=TZ))
    posts = {p["item_id"]: p for p in snap["posts"]}
    assert posts["11111111"]["clicks_real"] == 1
    assert posts["33333333"]["clicks_real"] is None and posts["33333333"]["clicks_total"] is None
    ab = {r["arm"]: r for r in snap["insights"]["ab"]}
    assert ab["B"]["clicks"] is None and ab["B"]["views"] == 0 and ab["B"]["per_1k"] is None
    assert ab["A"]["clicks"] == 1 and ab["A"]["views"] == 120
    assert snap["click_kinds"]["real"] == 1  # ยังมีข้อมูลบางส่วน


def test_no_click_report_at_all_gives_no_totals(tmp_path):
    _setup(tmp_path)
    (tmp_path / "click-reports" / "r.csv").unlink()
    snap = ds.build_snapshot(tmp_path, NOW)
    assert snap["click_kinds"] is None
    assert all(p["clicks_real"] is None for p in snap["posts"])
