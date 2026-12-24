"""theme_snippet: เกณฑ์ขั้นต่ำ, การตัดประเภทที่เพิ่งโพสต์ และ config ของ snippet"""
from datetime import date

from scripts import theme_snippet as ts


def _product(**kw):
    p = {"item_id": "1", "name": "ที่จัดระเบียบ", "price_range": "฿129", "sales_count": 6000,
         "rating": 4.9, "commission_rate": 10, "stock": None, "image_urls": ["https://x/y"]}
    return {**p, **kw}


def test_floor():
    assert ts.floor_pass(_product(), set(), [])
    for bad in ({"sales_count": 4999}, {"rating": 4.7}, {"rating": None}, {"price_range": "฿99-300"},
                {"commission_rate": 1}, {"stock": 0}, {"name": "ม่านกันแสง"}):
        assert not ts.floor_pass(_product(**bad), set(), ["ม่าน"]), bad
    assert not ts.floor_pass(_product(), {"1"}, [])


def test_recent_types_uses_window_and_queue():
    index = [{"product_type": "mop", "posted_date": "2026-12-17"},
             {"product_type": "yoga_mat", "posted_date": "2026-11-01"}]
    got = ts.recent_types(date(2026, 12, 23), index, [{"product_type": "basket"}])
    assert got == {"mop", "basket"}


def test_sheet_keeps_hand_picked_order_and_link():
    data = {"products": [_product(), _product(item_id="2")], "links": {"2": {"link": "https://s.shopee.co.th/a"}}}
    got = ts.sheet_entries(data, set(), [], ["2", "1"])
    assert [e["item_id"] for e in got] == ["2", "1"]
    assert got[0]["affiliate_link"] and not got[1]["affiliate_link"]


def test_config_link_floor():
    link = ts.build_config(date(2026, 12, 27), set(), ["ม่าน"])["link"]
    assert (link["min_sales"], link["min_rating"], link["top_n"], link["sub4"]) == (5000, 4.8, 40, "FB20261227")
