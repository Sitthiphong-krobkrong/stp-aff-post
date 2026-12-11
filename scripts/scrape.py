"""
Shopee affiliate dashboard scraper helpers
ใช้คู่กับ Claude Code + Chrome MCP เพื่อดึงข้อมูลสินค้าจาก dashboard
"""

import json
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


@dataclass
class Product:
    """ข้อมูลสินค้าจาก Shopee affiliate dashboard"""

    name: str
    shop_name: str
    affiliate_link: str
    image_urls: list[str] = field(default_factory=list)
    commission_rate: float | None = None  # เปอร์เซ็นต์ เช่น 10.0
    sales_count: int | None = None
    category: str = ""
    item_id: str = ""
    product_type: str = ""  # snake_case slug เช่น vegetable_slicer, tumbler
    price_range: str = ""  # เก็บเป็น string range เช่น "199-299" (ไม่โพสต์ ใช้ reference)
    rating: float | None = None  # คะแนนเฉลี่ยจาก listing เช่น 4.8
    review_count: int | None = None  # จำนวนรีวิวจาก listing
    scraped_at: str = field(default_factory=lambda: datetime.now(ZoneInfo("Asia/Bangkok")).isoformat())

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Post:
    """โพสต์ที่สร้างจากสินค้า + สถิติ performance"""

    product_id: int
    caption: str
    affiliate_link: str
    sub_id: str = ""
    platform: str = "facebook"
    image_paths: list[str] = field(default_factory=list)
    status: str = "draft"  # draft → ready → posted → archived
    posted_at: str = ""
    fb_post_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(ZoneInfo("Asia/Bangkok")).replace(tzinfo=None).isoformat())
    id: int | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PostStats:
    """สถิติ performance ของโพสต์ — บันทึกได้หลายครั้ง (time series)"""

    post_id: int
    clicks: int = 0
    orders: int = 0
    commission: float = 0.0
    reach: int = 0
    engagement: int = 0
    views: int | None = None
    followers_gained: int | None = None
    source_note: str = ""
    recorded_at: str = field(default_factory=lambda: datetime.now(ZoneInfo("Asia/Bangkok")).replace(tzinfo=None).isoformat())
    id: int | None = None


# ---------------------------------------------------------------------------
# Save / Load
# ---------------------------------------------------------------------------

SCRAPE_DIR = Path("output/research/01-scrapes")
LEGACY_SCRAPE_DIR = Path("output/.scrape")


def save_products(products: list[Product], batch_name: str = "") -> Path:
    """บันทึกข้อมูลสินค้าที่ค้นพบ — เก็บใน output/research/01-scrapes/"""
    SCRAPE_DIR.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now(ZoneInfo("Asia/Bangkok")).replace(tzinfo=None).strftime("%Y%m%d-%H%M%S")
    suffix = f"-{batch_name}" if batch_name else ""
    filename = f"products-{stamp}{suffix}.json"
    path = SCRAPE_DIR / filename

    data = {
        "scraped_at": datetime.now(ZoneInfo("Asia/Bangkok")).replace(tzinfo=None).isoformat(),
        "count": len(products),
        "products": [p.to_dict() for p in products],
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_products(path: Path) -> list[Product]:
    """โหลดสินค้าจาก JSON ที่ save ไว้"""
    raw = json.loads(path.read_text(encoding="utf-8"))
    products = []
    for item in raw["products"]:
        item.pop("scraped_at", None)
        products.append(Product(**item))
    return products


def latest_scrape() -> Path | None:
    """หา scrape file ล่าสุด"""
    files = [
        path
        for directory in (SCRAPE_DIR, LEGACY_SCRAPE_DIR)
        if directory.exists()
        for path in directory.glob("products-*.json")
    ]
    return max(files, key=lambda path: path.name) if files else None


# ---------------------------------------------------------------------------
# Image download
# ---------------------------------------------------------------------------

def download_images(product: Product, output_dir: Path) -> list[Path]:
    """ดาวน์โหลดรูปอ้างอิงเข้า original/ ของ package ที่เลือกทำโพสต์แล้ว"""
    original_dir = output_dir / "original"
    original_dir.mkdir(parents=True, exist_ok=True)

    saved: list[Path] = []
    for i, url in enumerate(product.image_urls):
        ext = _guess_ext(url)
        dest = original_dir / f"img-{i}{ext}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                dest.write_bytes(resp.read())
            saved.append(dest)
        except Exception as e:
            print(f"[WARN] download failed: {url} — {e}")
    return saved


def _guess_ext(url: str) -> str:
    """เดา extension จาก URL"""
    lower = url.split("?")[0].lower()
    for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        if lower.endswith(ext):
            return ext
    return ".jpg"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("Usage: import scrape helpers จาก Claude Code")
    print()
    print("Functions:")
    print("  save_products(products, batch_name)  — บันทึกสินค้าเป็น JSON")
    print("  load_products(path)                  — โหลดสินค้าจาก JSON")
    print("  latest_scrape()                      — หา scrape file ล่าสุด")
    print("  download_images(product, output_dir)  — ดาวน์โหลดรูปสินค้า")
