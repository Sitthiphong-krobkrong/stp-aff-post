"""
Experimental Shopee affiliate dashboard scraper — Playwright + stealth mode.
Shopee SSO has not worked reliably with this browser profile. Use the
logged-in Chrome workflow in scripts/bookmarklet.js for actual imports.

Usage:
    from scripts.scraper import scrape_shopee_products
    products = await scrape_shopee_products()
"""

import asyncio
import re
from pathlib import Path

from playwright.async_api import Page, async_playwright
from playwright_stealth import Stealth

from scripts.scrape import Product

DASHBOARD_URL = "https://affiliate.shopee.co.th"
PRODUCT_LIST_URLS = [
    "https://affiliate.shopee.co.th/offer/product-link",
    "https://affiliate.shopee.co.th/offer/custom-link",
]


PROFILE_DIR = str(Path(__file__).resolve().parent.parent / "output" / ".browser-profile")

# Stealth config — ซ่อน automation flags ให้ดูเหมือน browser จริง
STEALTH = Stealth(
    navigator_webdriver=True,       # ซ่อน navigator.webdriver = true
    navigator_plugins=True,         # fake plugins
    navigator_languages=True,
    navigator_languages_override=("th-TH", "th", "en-US", "en"),
    navigator_platform=True,
    navigator_platform_override="MacIntel",
    navigator_vendor=True,
    navigator_vendor_override="Google Inc.",
    webgl_vendor=True,
    chrome_runtime=True,            # fake window.chrome
)


async def scrape_shopee_products(
    headless: bool = False,
    max_products: int = 20,
) -> list[Product]:
    """เปิด Chromium + stealth mode ด้วย persistent profile
    ครั้งแรก: ต้อง login ใน browser — session จำไว้ครั้งต่อไปไม่ต้อง login ซ้ำ
    """
    async with async_playwright() as pw:
        print(f"[SCRAPE] เปิด browser + stealth (profile: {PROFILE_DIR})...")
        context = await pw.chromium.launch_persistent_context(
            user_data_dir=PROFILE_DIR,
            headless=headless,
            viewport={"width": 1280, "height": 900},
            locale="th-TH",
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-first-run",
                "--no-default-browser-check",
            ],
        )

        # apply stealth scripts ให้ทุก page ใหม่ที่เปิด
        await STEALTH.apply_stealth_async(context)

        page = context.pages[0] if context.pages else await context.new_page()

        # ไปที่ dashboard
        print("[SCRAPE] เปิด Shopee affiliate dashboard...")
        await page.goto(DASHBOARD_URL, wait_until="networkidle", timeout=30000)

        # ตรวจว่า login แล้ว
        logged_in = await _check_logged_in(page)
        if not logged_in:
            # ไปหน้า login ให้ user login ได้
            print("[SCRAPE] ยังไม่ได้ login — เปิดหน้า login...")
            login_btn = await page.query_selector(
                "a[href*='login'], a:has-text('Login'), "
                "button:has-text('Login'), a:has-text('Sign In'), "
                "a:has-text('Log In')"
            )
            if login_btn:
                print("[SCRAPE] พบปุ่ม login — กดเลย...")
                await login_btn.click()
                await page.wait_for_timeout(2000)

            print("")
            print("=" * 60)
            print("[!] กรุณา login ใน browser ที่เปิดขึ้นมา")
            print("    scan QR code / กรอก username+password")
            print("    login เสร็จ script จะไปต่อเอง")
            print("    รอได้ 5 นาที ไม่ต้องรีบ...")
            print("=" * 60)
            print("")

            # รอจน login — เช็คทุก 8 วินาที, รอ 5 นาที
            for attempt in range(38):
                try:
                    await page.wait_for_timeout(8000)
                except Exception:
                    print("[SCRAPE] browser ถูกปิด")
                    return []

                try:
                    current = page.url
                    # ยังอยู่หน้า login → รอต่อ
                    if any(x in current for x in ["/login", "/buyer/login", "/signup", "passport"]):
                        if attempt % 4 == 0:
                            mins = (attempt * 8) // 60
                            secs = (attempt * 8) % 60
                            print(f"[SCRAPE] รอ login... ({mins}m{secs}s)")
                        continue

                    # ออกจากหน้า login แล้ว → ไป affiliate dashboard
                    if "affiliate.shopee.co.th" not in current:
                        print("[SCRAPE] login Shopee สำเร็จ — ไป affiliate...")
                        await page.goto(DASHBOARD_URL, wait_until="networkidle", timeout=20000)

                    # affiliate ยังเป็น landing page → กดปุ่ม login/SSO
                    if not await _check_logged_in(page):
                        await _click_affiliate_login(page)
                        await page.wait_for_timeout(3000)
                except Exception:
                    continue

                if await _check_logged_in(page):
                    print("[SCRAPE] เข้า affiliate dashboard สำเร็จ!")
                    break
            else:
                print("[SCRAPE] หมดเวลารอ login (5 นาที)")
                try:
                    await context.close()
                except Exception:
                    pass
                return []

        products = await _scrape_product_pages(page, max_products)
        print(f"[SCRAPE] ดึงได้ {len(products)} สินค้า")
        await context.close()
        return products


async def _click_affiliate_login(page: Page):
    """กดปุ่ม login/SSO บน affiliate landing page
    หลัง login shopee.co.th แล้ว กดปุ่มนี้จะ SSO เข้า dashboard ได้เลย
    """
    selectors = [
        "a:has-text('Log In')",
        "a:has-text('Login')",
        "button:has-text('Log In')",
        "button:has-text('Login')",
        "a:has-text('Sign In')",
        "a[href*='login']",
        # Thai text
        "a:has-text('เข้าสู่ระบบ')",
        "button:has-text('เข้าสู่ระบบ')",
    ]
    for sel in selectors:
        try:
            btn = await page.query_selector(sel)
            if btn and await btn.is_visible():
                text = (await btn.inner_text()).strip()
                print(f"[SCRAPE] กดปุ่ม '{text}' บน affiliate page...")
                await btn.click()
                await page.wait_for_load_state("networkidle", timeout=15000)
                return
        except Exception:
            continue
    print("[SCRAPE] ไม่เจอปุ่ม login บน affiliate page")


async def _scrape_product_pages(page: Page, max_products: int) -> list[Product]:
    """ไปหน้า product list แล้วดึงสินค้า"""
    print("[SCRAPE] ไปหน้า product list...")
    for url in PRODUCT_LIST_URLS:
        try:
            await page.goto(url, wait_until="networkidle", timeout=15000)
            has_products = await page.query_selector("[class*='product'], [class*='item'], table tbody tr")
            if has_products:
                print(f"[SCRAPE] พบ product list ที่ {url}")
                break
        except Exception:
            continue

    await page.wait_for_timeout(3000)
    return await _extract_products(page, max_products)


async def _check_logged_in(page: Page) -> bool:
    """เช็คว่า login Shopee affiliate แล้วหรือยัง
    ถ้า login แล้ว: URL ต้องอยู่บน affiliate.shopee.co.th (ไม่ redirect ออก)
    ถ้ายังไม่ login: จะ redirect ไป shopee.co.th หน้า login / landing
    """
    url = page.url

    # ถ้า redirect ออกจาก affiliate subdomain → ยังไม่ login
    if "affiliate.shopee.co.th" not in url:
        print(f"[LOGIN] redirect ออกจาก affiliate → {url[:80]}")
        return False

    # ถ้า URL มี /login หรือ passport → ยังไม่ login
    if "/login" in url or "passport" in url:
        print(f"[LOGIN] อยู่หน้า login → {url[:80]}")
        return False

    # เช็คว่า page มี content ของ affiliate dashboard จริงๆ
    # (ไม่ใช่แค่ skeleton/loading)
    text = await page.inner_text("body")

    # affiliate dashboard จะมีคำเหล่านี้ถ้า login แล้ว
    dashboard_keywords = [
        "commission",
        "earnings",
        "product link",
        "performance",
        "my report",
        "total click",
        "total order",
    ]
    matched = sum(1 for kw in dashboard_keywords if kw.lower() in text.lower())
    if matched >= 2:
        print(f"[LOGIN] พบ dashboard keywords ({matched} matches) → login แล้ว")
        return True

    print(f"[LOGIN] ไม่พบ dashboard content (matched={matched}) — text[:200]: {text[:200]}")
    return False


async def _extract_products(page: Page, max_products: int) -> list[Product]:
    """ดึงข้อมูลสินค้าจากหน้า — ลอง selectors หลายแบบ"""
    products = []

    # ลองดึงจาก page content ทั้งหมด
    content = await page.content()

    # Strategy 1: ดึงจาก table rows
    rows = await page.query_selector_all("table tbody tr")
    if rows:
        print(f"[SCRAPE] พบ table rows: {len(rows)}")
        for row in rows[:max_products]:
            product = await _parse_table_row(row)
            if product:
                products.append(product)
        if products:
            return products

    # Strategy 2: ดึงจาก card/item elements
    cards = await page.query_selector_all("[class*='product-card'], [class*='item-card'], [class*='ProductItem'], [class*='offer-item']")
    if cards:
        print(f"[SCRAPE] พบ cards: {len(cards)}")
        for card in cards[:max_products]:
            product = await _parse_card(card)
            if product:
                products.append(product)
        if products:
            return products

    # Strategy 3: ดึงจาก structured data ทั้งหน้า
    print("[SCRAPE] ลองดึงจาก page text...")
    products = await _extract_from_page_text(page, max_products)

    return products


async def _parse_table_row(row) -> Product | None:
    """Parse สินค้าจาก table row"""
    try:
        cells = await row.query_selector_all("td")
        if len(cells) < 3:
            return None

        # ดึง text จากทุก cell
        texts = []
        for cell in cells:
            text = (await cell.inner_text()).strip()
            texts.append(text)

        # ดึงรูป
        img = await row.query_selector("img")
        image_url = await img.get_attribute("src") if img else ""

        # ดึง link
        link = await row.query_selector("a[href*='shp.ee'], a[href*='shopee']")
        href = await link.get_attribute("href") if link else ""

        # หา commission (ตัวเลขที่มี %)
        commission = None
        for t in texts:
            match = re.search(r"(\d+\.?\d*)%", t)
            if match:
                commission = float(match.group(1))
                break

        # หาชื่อสินค้า (cell ยาวสุดที่ไม่ใช่ตัวเลข)
        name = max(
            (t for t in texts if len(t) > 5 and not t.replace(".", "").replace(",", "").replace("%", "").isdigit()),
            key=len,
            default=texts[0] if texts else "",
        )

        if not name:
            return None

        return Product(
            name=name,
            shop_name="",
            affiliate_link=href,
            image_urls=[image_url] if image_url else [],
            commission_rate=commission,
            item_id="",
        )
    except Exception:
        return None


async def _parse_card(card) -> Product | None:
    """Parse สินค้าจาก card element"""
    try:
        text = (await card.inner_text()).strip()
        if not text or len(text) < 5:
            return None

        # ดึงรูป
        img = await card.query_selector("img")
        image_url = await img.get_attribute("src") if img else ""

        # ดึง link
        link = await card.query_selector("a[href]")
        href = await link.get_attribute("href") if link else ""

        # หา commission
        commission = None
        match = re.search(r"(\d+\.?\d*)%", text)
        if match:
            commission = float(match.group(1))

        # ชื่อ = บรรทัดแรกที่ยาวพอ
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        name = next((l for l in lines if len(l) > 5), lines[0] if lines else "")

        return Product(
            name=name,
            shop_name="",
            affiliate_link=href,
            image_urls=[image_url] if image_url else [],
            commission_rate=commission,
            item_id="",
        )
    except Exception:
        return None


async def _extract_from_page_text(page: Page, max_products: int) -> list[Product]:
    """Fallback: ดึงจาก text ทั้งหน้า"""
    products = []
    # ดึงทุก link ที่มี shopee
    links = await page.query_selector_all("a[href*='shopee'], a[href*='shp.ee']")
    for link in links[:max_products]:
        try:
            text = (await link.inner_text()).strip()
            href = await link.get_attribute("href") or ""
            if text and len(text) > 5:
                # ดึงรูปใกล้ๆ
                parent = await link.query_selector("xpath=..")
                img = await parent.query_selector("img") if parent else None
                image_url = await img.get_attribute("src") if img else ""

                products.append(Product(
                    name=text[:100],
                    shop_name="",
                    affiliate_link=href,
                    image_urls=[image_url] if image_url else [],
                    item_id="",
                ))
        except Exception:
            continue
    return products


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def run_scrape(headless: bool = False, max_products: int = 20) -> list[Product]:
    """Sync wrapper สำหรับเรียกจาก CLI"""
    return asyncio.run(scrape_shopee_products(headless=headless, max_products=max_products))


if __name__ == "__main__":
    products = run_scrape(headless=False)
    for i, p in enumerate(products, 1):
        print(f"{i}. {p.name[:50]} | comm={p.commission_rate} | link={p.affiliate_link[:40]}")
