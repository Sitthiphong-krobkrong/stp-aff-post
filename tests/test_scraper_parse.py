"""
Unit tests สำหรับ scripts/scraper.py — parser ใช้ fake element (ไม่เปิด browser / ไม่ยิง network)
ครอบ: _parse_table_row, _parse_card, _extract_from_page_text, _extract_products fallback, _check_logged_in
"""

import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import scraper


def run(coro):
    return asyncio.run(coro)


class FakeEl:
    """จำลอง Playwright ElementHandle เท่าที่ parser เรียกใช้"""

    def __init__(self, text="", attrs=None, children=None, many=None):
        self._text = text
        self._attrs = attrs or {}
        self._children = children or {}  # selector -> element เดี่ยว
        self._many = many or {}          # selector -> list

    async def inner_text(self):
        return self._text

    async def get_attribute(self, name):
        return self._attrs.get(name)

    async def query_selector(self, sel):
        return self._children.get(sel)

    async def query_selector_all(self, sel):
        return self._many.get(sel, [])


class FakePage(FakeEl):
    def __init__(self, url="https://affiliate.shopee.co.th/dashboard", body="", **kw):
        super().__init__(**kw)
        self.url = url
        self._body = body

    async def inner_text(self, selector="body"):
        return self._body

    async def content(self):
        return "<html></html>"


def _row(cells, img=None, href=None):
    children = {}
    if img:
        children["img"] = FakeEl(attrs={"src": img})
    if href:
        children["a[href*='shp.ee'], a[href*='shopee']"] = FakeEl(attrs={"href": href})
    return FakeEl(many={"td": [FakeEl(text=t) for t in cells]}, children=children)


# ---------------------------------------------------------------------------
# _parse_table_row
# ---------------------------------------------------------------------------

def test_table_row_extracts_name_commission_image_link():
    row = _row(["1", "พัดลมพกพาไร้สาย USB ชาร์จได้", "10.5%", "฿199"],
               img="https://cf.shopee.co.th/a.jpg", href="https://shp.ee/abc")
    p = run(scraper._parse_table_row(row))
    assert p.name == "พัดลมพกพาไร้สาย USB ชาร์จได้"  # cell ยาวสุดที่ไม่ใช่ตัวเลข
    assert p.commission_rate == 10.5
    assert p.image_urls == ["https://cf.shopee.co.th/a.jpg"]
    assert p.affiliate_link == "https://shp.ee/abc"


def test_table_row_too_few_cells_returns_none():
    assert run(scraper._parse_table_row(_row(["a", "b"]))) is None


def test_table_row_without_img_or_link_defaults_empty():
    p = run(scraper._parse_table_row(_row(["1", "ชั้นวางของในห้องน้ำ", "5%"])))
    assert p.image_urls == []
    assert p.affiliate_link == ""
    assert p.commission_rate == 5.0


def test_table_row_no_percent_means_commission_none():
    p = run(scraper._parse_table_row(_row(["1", "ชั้นวางของในห้องน้ำ", "฿99"])))
    assert p.commission_rate is None


def test_table_row_exception_is_swallowed():
    class Boom(FakeEl):
        async def query_selector_all(self, sel):
            raise RuntimeError("detached")

    assert run(scraper._parse_table_row(Boom())) is None


# ---------------------------------------------------------------------------
# _parse_card
# ---------------------------------------------------------------------------

def test_card_takes_first_long_line_as_name():
    card = FakeEl(
        text="Hot\nแปรงขัดห้องน้ำด้ามยาว\nค่าคอม 8.25%",
        children={"img": FakeEl(attrs={"src": "https://x/i.jpg"}),
                  "a[href]": FakeEl(attrs={"href": "https://shp.ee/z"})},
    )
    p = run(scraper._parse_card(card))
    assert p.name == "แปรงขัดห้องน้ำด้ามยาว"
    assert p.commission_rate == 8.25
    assert p.affiliate_link == "https://shp.ee/z"


@pytest.mark.parametrize("text", ["", "abc"])
def test_card_empty_or_tiny_text_returns_none(text):
    assert run(scraper._parse_card(FakeEl(text=text))) is None


# ---------------------------------------------------------------------------
# _extract_from_page_text
# ---------------------------------------------------------------------------

def test_page_text_fallback_filters_short_text_and_respects_limit():
    parent = FakeEl(children={"img": FakeEl(attrs={"src": "https://x/p.jpg"})})
    good = FakeEl(text="ผ้าเช็ดตัวนาโนซับน้ำดี", attrs={"href": "https://shopee.co.th/p1"},
                  children={"xpath=..": parent})
    short = FakeEl(text="สั้น", attrs={"href": "https://shopee.co.th/p2"})
    good2 = FakeEl(text="กล่องเก็บของพับได้ใหญ่", attrs={"href": "https://shopee.co.th/p3"})
    page = FakePage(many={"a[href*='shopee'], a[href*='shp.ee']": [good, short, good2]})

    out = run(scraper._extract_from_page_text(page, max_products=3))
    assert [p.name for p in out] == ["ผ้าเช็ดตัวนาโนซับน้ำดี", "กล่องเก็บของพับได้ใหญ่"]
    assert out[0].image_urls == ["https://x/p.jpg"]

    # limit ตัดที่ link ก่อนกรองชื่อสั้น: 2 link แรก = good + short -> เหลือ 1
    out = run(scraper._extract_from_page_text(page, max_products=2))
    assert [p.name for p in out] == ["ผ้าเช็ดตัวนาโนซับน้ำดี"]


def test_page_text_name_truncated_to_100_chars():
    el = FakeEl(text="ก" * 300, attrs={"href": "https://shopee.co.th/p"})
    page = FakePage(many={"a[href*='shopee'], a[href*='shp.ee']": [el]})
    out = run(scraper._extract_from_page_text(page, 5))
    assert len(out[0].name) == 100


# ---------------------------------------------------------------------------
# _extract_products strategy order
# ---------------------------------------------------------------------------

def test_extract_products_prefers_table_rows_and_limits():
    rows = [_row(["1", f"สินค้าทดสอบหมายเลข {i}", "5%"]) for i in range(5)]
    page = FakePage(many={"table tbody tr": rows})
    out = run(scraper._extract_products(page, max_products=3))
    assert len(out) == 3


def test_extract_products_falls_back_to_cards_when_rows_unparseable():
    bad_rows = [_row(["a", "b"])]  # < 3 cells -> None ทั้งหมด
    card = FakeEl(text="หมอนรองคอเมมโมรี่โฟม\n7%")
    page = FakePage(many={
        "table tbody tr": bad_rows,
        "[class*='product-card'], [class*='item-card'], [class*='ProductItem'], [class*='offer-item']": [card],
    })
    out = run(scraper._extract_products(page, 10))
    assert [p.name for p in out] == ["หมอนรองคอเมมโมรี่โฟม"]


def test_extract_products_empty_page_returns_empty():
    assert run(scraper._extract_products(FakePage(), 10)) == []


# ---------------------------------------------------------------------------
# _check_logged_in
# ---------------------------------------------------------------------------

def test_logged_in_false_when_redirected_off_affiliate():
    assert run(scraper._check_logged_in(FakePage(url="https://shopee.co.th/buyer/login"))) is False


@pytest.mark.parametrize("path", ["/login", "/passport/x"])
def test_logged_in_false_on_login_or_passport_url(path):
    page = FakePage(url="https://affiliate.shopee.co.th" + path, body="commission earnings")
    assert run(scraper._check_logged_in(page)) is False


def test_logged_in_true_needs_two_keywords():
    two = FakePage(body="My Report ... Total Click 12 ... Commission")
    one = FakePage(body="Commission only")
    assert run(scraper._check_logged_in(two)) is True
    assert run(scraper._check_logged_in(one)) is False


# ---------------------------------------------------------------------------
# guard: ห้ามเปิด browser แบบมีหน้าต่าง
# ---------------------------------------------------------------------------

def test_visible_browser_is_refused_before_any_playwright_import():
    with pytest.raises(RuntimeError):
        run(scraper.scrape_shopee_products(headless=False))
