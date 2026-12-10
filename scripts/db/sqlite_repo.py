"""
SQLite implementation ของ ProductRepository
DB file เก็บที่ output/stp_aff.db (อยู่ใน .gitignore แล้ว)
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from scripts.db.models import SCHEMA_SQL
from scripts.product_type import infer_type_family
from scripts.scrape import Post, PostStats, Product

DEFAULT_DB_PATH = Path("output/stp_aff.db")


class SQLiteProductRepository:
    """SQLite implementation — ใช้สำหรับ local dev / single user"""

    def __init__(self, db_path: Path = DEFAULT_DB_PATH):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._db_path = db_path
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._init_schema()

    def _init_schema(self):
        self._conn.executescript(SCHEMA_SQL)
        post_columns = {
            row["name"] for row in self._conn.execute("PRAGMA table_info(posts)")
        }
        if "sub_id" not in post_columns:
            self._conn.execute(
                "ALTER TABLE posts ADD COLUMN sub_id TEXT NOT NULL DEFAULT ''"
            )
        stats_columns = {
            row["name"] for row in self._conn.execute("PRAGMA table_info(post_stats)")
        }
        stats_migrations = {
            "views": "INTEGER",
            "followers_gained": "INTEGER",
            "source_note": "TEXT NOT NULL DEFAULT ''",
        }
        for column, definition in stats_migrations.items():
            if column not in stats_columns:
                self._conn.execute(
                    f"ALTER TABLE post_stats ADD COLUMN {column} {definition}"
                )
        product_columns = {
            row["name"] for row in self._conn.execute("PRAGMA table_info(products)")
        }
        product_migrations = {
            "rating": "REAL",
            "review_count": "INTEGER",
            "product_type": "TEXT NOT NULL DEFAULT ''",
        }
        for column, definition in product_migrations.items():
            if column not in product_columns:
                self._conn.execute(
                    f"ALTER TABLE products ADD COLUMN {column} {definition}"
                )
        self._conn.commit()

    def close(self):
        self._conn.close()

    # -- save --

    def save_batch(self, products: list[Product], batch_name: str = "") -> int:
        now = datetime.now().isoformat()
        cur = self._conn.execute(
            "INSERT INTO batches (name, source, product_count, scraped_at) VALUES (?, ?, ?, ?)",
            (batch_name, "shopee", len(products), now),
        )
        batch_id = cur.lastrowid

        for p in products:
            self._conn.execute(
                """INSERT OR REPLACE INTO products
                   (batch_id, item_id, name, shop_name, affiliate_link,
                    image_urls, commission_rate, sales_count, category,
                    price_range, rating, review_count, product_type, scraped_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    batch_id,
                    p.item_id,
                    p.name,
                    p.shop_name,
                    p.affiliate_link,
                    json.dumps(p.image_urls, ensure_ascii=False),
                    p.commission_rate,
                    p.sales_count,
                    p.category,
                    p.price_range,
                    p.rating,
                    p.review_count,
                    # ไม่มี product_type จาก scrape → infer family จากชื่อ เพื่อให้ dedup ตามประเภททำงาน
                    p.product_type or infer_type_family(p.name),
                    p.scraped_at,
                ),
            )

        self._conn.commit()
        return batch_id

    # -- read --

    def get_batch(self, batch_id: int) -> list[Product]:
        rows = self._conn.execute(
            "SELECT * FROM products WHERE batch_id = ?", (batch_id,)
        ).fetchall()
        return [self._row_to_product(r) for r in rows]

    def latest_batch(self) -> tuple[int, list[Product]] | None:
        row = self._conn.execute(
            "SELECT id FROM batches ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        batch_id = row["id"]
        return batch_id, self.get_batch(batch_id)

    def list_batches(self) -> list[dict]:
        rows = self._conn.execute(
            "SELECT id, name, source, product_count, scraped_at FROM batches ORDER BY id DESC"
        ).fetchall()
        return [dict(r) for r in rows]

    # -- search --

    def search_products(
        self,
        *,
        min_commission: float | None = None,
        min_sales: int | None = None,
        category: str | None = None,
        keyword: str | None = None,
        limit: int = 50,
    ) -> list[Product]:
        clauses: list[str] = []
        params: list = []

        if min_commission is not None:
            clauses.append("commission_rate >= ?")
            params.append(min_commission)
        if min_sales is not None:
            clauses.append("sales_count >= ?")
            params.append(min_sales)
        if category:
            clauses.append("category LIKE ?")
            params.append(f"%{category}%")
        if keyword:
            clauses.append("(name LIKE ? OR shop_name LIKE ?)")
            params.extend([f"%{keyword}%", f"%{keyword}%"])

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM products {where} ORDER BY id DESC LIMIT ?"
        params.append(limit)

        rows = self._conn.execute(sql, params).fetchall()
        return [self._row_to_product(r) for r in rows]

    def get_product_history(self, item_id: str) -> list[Product]:
        rows = self._conn.execute(
            "SELECT * FROM products WHERE item_id = ? ORDER BY scraped_at DESC",
            (item_id,),
        ).fetchall()
        return [self._row_to_product(r) for r in rows]

    def get_product_by_id(self, product_id: int) -> Product | None:
        row = self._conn.execute(
            "SELECT * FROM products WHERE id = ?", (product_id,)
        ).fetchone()
        return self._row_to_product(row) if row else None

    def get_posted_item_ids(self) -> set[str]:
        """ดึง item_id ของสินค้าที่เคยสร้างโพสต์แล้ว (ทุก status)"""
        rows = self._conn.execute(
            """SELECT DISTINCT pr.item_id
               FROM posts p JOIN products pr ON p.product_id = pr.id
               WHERE pr.item_id != ''"""
        ).fetchall()
        return {r["item_id"] for r in rows}

    def get_product_db_id(self, item_id: str) -> int | None:
        """หา DB primary key ของสินค้าล่าสุดจาก item_id"""
        row = self._conn.execute(
            "SELECT id FROM products WHERE item_id = ? ORDER BY id DESC LIMIT 1",
            (item_id,),
        ).fetchone()
        return row["id"] if row else None

    # -- Post --

    def create_post(self, post: Post) -> int:
        cur = self._conn.execute(
            """INSERT INTO posts
               (product_id, platform, caption, affiliate_link, sub_id,
                image_paths, status, posted_at, fb_post_id, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                post.product_id,
                post.platform,
                post.caption,
                post.affiliate_link,
                post.sub_id,
                json.dumps(post.image_paths, ensure_ascii=False),
                post.status,
                post.posted_at,
                post.fb_post_id,
                post.created_at,
            ),
        )
        self._conn.commit()
        return cur.lastrowid

    def update_post_status(self, post_id: int, status: str, fb_post_id: str = "") -> None:
        params: list = [status]
        set_clause = "status = ?"
        if status == "posted":
            set_clause += ", posted_at = ?"
            params.append(datetime.now().isoformat())
        if fb_post_id:
            set_clause += ", fb_post_id = ?"
            params.append(fb_post_id)
        params.append(post_id)
        self._conn.execute(f"UPDATE posts SET {set_clause} WHERE id = ?", params)
        self._conn.commit()

    def get_post(self, post_id: int) -> Post | None:
        row = self._conn.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
        return self._row_to_post(row) if row else None

    def list_posts(self, status: str | None = None) -> list[Post]:
        if status:
            rows = self._conn.execute(
                "SELECT * FROM posts WHERE status = ? ORDER BY id DESC", (status,)
            ).fetchall()
        else:
            rows = self._conn.execute("SELECT * FROM posts ORDER BY id DESC").fetchall()
        return [self._row_to_post(r) for r in rows]

    # -- Post Stats --

    def record_stats(self, stats: PostStats) -> int:
        cur = self._conn.execute(
            """INSERT INTO post_stats
               (post_id, clicks, orders, commission, reach, engagement,
                views, followers_gained, source_note, recorded_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                stats.post_id,
                stats.clicks,
                stats.orders,
                stats.commission,
                stats.reach,
                stats.engagement,
                stats.views,
                stats.followers_gained,
                stats.source_note,
                stats.recorded_at,
            ),
        )
        self._conn.commit()
        return cur.lastrowid

    def get_post_stats(self, post_id: int) -> list[PostStats]:
        rows = self._conn.execute(
            "SELECT * FROM post_stats WHERE post_id = ? ORDER BY recorded_at DESC",
            (post_id,),
        ).fetchall()
        return [self._row_to_stats(r) for r in rows]

    def top_posts(self, order_by: str = "clicks", limit: int = 10) -> list[dict]:
        # aggregate latest stats per post
        allowed = {
            "clicks", "orders", "commission", "reach", "engagement",
            "views", "followers_gained",
        }
        col = order_by if order_by in allowed else "clicks"
        rows = self._conn.execute(
            f"""SELECT p.id as post_id, pr.name as product_name,
                       p.status, p.posted_at,
                       COALESCE(s.clicks, 0) as clicks,
                       COALESCE(s.orders, 0) as orders,
                       COALESCE(s.commission, 0) as commission,
                       COALESCE(s.reach, 0) as reach,
                       COALESCE(s.engagement, 0) as engagement,
                       s.views as views,
                       s.followers_gained as followers_gained
                FROM posts p
                JOIN products pr ON p.product_id = pr.id
                LEFT JOIN (
                    SELECT post_id, clicks, orders, commission, reach, engagement,
                           views, followers_gained,
                           ROW_NUMBER() OVER (PARTITION BY post_id ORDER BY recorded_at DESC) as rn
                    FROM post_stats
                ) s ON s.post_id = p.id AND s.rn = 1
                ORDER BY {col} DESC
                LIMIT ?""",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    # -- helpers --

    @staticmethod
    def _row_to_post(row: sqlite3.Row) -> Post:
        return Post(
            product_id=row["product_id"],
            caption=row["caption"],
            affiliate_link=row["affiliate_link"],
            sub_id=row["sub_id"],
            platform=row["platform"],
            image_paths=json.loads(row["image_paths"]),
            status=row["status"],
            posted_at=row["posted_at"] or "",
            fb_post_id=row["fb_post_id"],
            created_at=row["created_at"],
            id=row["id"],
        )

    @staticmethod
    def _row_to_stats(row: sqlite3.Row) -> PostStats:
        return PostStats(
            post_id=row["post_id"],
            clicks=row["clicks"],
            orders=row["orders"],
            commission=row["commission"],
            reach=row["reach"],
            engagement=row["engagement"],
            views=row["views"],
            followers_gained=row["followers_gained"],
            source_note=row["source_note"],
            recorded_at=row["recorded_at"],
            id=row["id"],
        )

    @staticmethod
    def _row_to_product(row: sqlite3.Row) -> Product:
        keys = row.keys()
        return Product(
            name=row["name"],
            shop_name=row["shop_name"],
            affiliate_link=row["affiliate_link"],
            image_urls=json.loads(row["image_urls"]),
            commission_rate=row["commission_rate"],
            sales_count=row["sales_count"],
            category=row["category"],
            item_id=row["item_id"],
            price_range=row["price_range"],
            rating=row["rating"] if "rating" in keys else None,
            review_count=row["review_count"] if "review_count" in keys else None,
            product_type=(row["product_type"] or "") if "product_type" in keys else "",
            scraped_at=row["scraped_at"],
        )
