"""
Repository interface — กำหนด contract สำหรับ data access
เปลี่ยน implementation (SQLite → PostgreSQL) โดยไม่กระทบ business logic
"""

from typing import Protocol

from scripts.scrape import Post, PostStats, Product


class ProductRepository(Protocol):
    """Interface สำหรับจัดการข้อมูลสินค้า + โพสต์ + สถิติ"""

    # -- Batch / Product --

    def save_batch(self, products: list[Product], batch_name: str = "") -> int:
        """บันทึก batch + products — return batch_id"""
        ...

    def get_batch(self, batch_id: int) -> list[Product]:
        """ดึงสินค้าทั้งหมดใน batch"""
        ...

    def latest_batch(self) -> tuple[int, list[Product]] | None:
        """ดึง batch ล่าสุด — return (batch_id, products) หรือ None"""
        ...

    def list_batches(self) -> list[dict]:
        """แสดง list ทุก batch — [{id, name, source, product_count, scraped_at}]"""
        ...

    def search_products(
        self,
        *,
        min_commission: float | None = None,
        min_sales: int | None = None,
        category: str | None = None,
        keyword: str | None = None,
        limit: int = 50,
    ) -> list[Product]:
        """ค้นหาสินค้าตาม filter — search ข้าม batch"""
        ...

    def get_product_history(self, item_id: str) -> list[Product]:
        """ดู history ของสินค้าข้าม batch (commission/sales เปลี่ยนยังไง)"""
        ...

    def get_product_by_id(self, product_id: int) -> Product | None:
        """ดึงสินค้าตาม DB primary key"""
        ...

    def get_posted_item_ids(self) -> set[str]:
        """ดึง item_id ของสินค้าที่เคยสร้างโพสต์แล้ว"""
        ...

    # -- Post --

    def create_post(self, post: Post) -> int:
        """สร้างโพสต์ — return post_id"""
        ...

    def update_post_status(self, post_id: int, status: str, fb_post_id: str = "") -> None:
        """อัพเดทสถานะโพสต์ (draft → ready → posted → archived)"""
        ...

    def get_post(self, post_id: int) -> Post | None:
        """ดึงโพสต์ตาม id"""
        ...

    def list_posts(self, status: str | None = None) -> list[Post]:
        """แสดง list โพสต์ — filter ตาม status ได้"""
        ...

    # -- Post Stats --

    def record_stats(self, stats: PostStats) -> int:
        """บันทึกสถิติโพสต์ (เรียกซ้ำได้ เก็บเป็น time series) — return stat_id"""
        ...

    def get_post_stats(self, post_id: int) -> list[PostStats]:
        """ดึงสถิติทั้งหมดของโพสต์ (เรียง newest first)"""
        ...

    def top_posts(self, order_by: str = "clicks", limit: int = 10) -> list[dict]:
        """สินค้าไหนได้ผลดี — sort by clicks/orders/commission"""
        ...
