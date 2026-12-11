from scripts.pool_coverage import coverage


def test_coverage_counts_missing_and_pass():
    raw = [
        {"item_id": "1", "name": "ok", "price_range": "฿200", "commission_rate": 10,
         "rating": 4.9, "sales_count": 6000},
        {"item_id": "2", "name": "no rating", "price_range": "฿200", "commission_rate": 10,
         "sales_count": 6000},
    ]
    r = coverage(raw)
    assert r["total"] == 2 and r["gate_pass"] == 1
    assert r["missing"]["rating"] == 1
    assert r["gate_reasons"] == {"rating_unknown": 1}
