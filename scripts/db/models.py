"""
Database models — schema definition สำหรับ scrape data

Tables:
  batches  — แต่ละครั้งที่ scrape (session)
  products — สินค้าที่ scrape ได้ (snapshot ณ เวลา scrape)
  posts    — โพสต์ที่สร้าง + สถิติ performance (click, order, commission)
"""

# SQL สำหรับสร้าง tables
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS batches (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL DEFAULT '',
    source        TEXT    NOT NULL DEFAULT 'shopee',
    product_count INTEGER NOT NULL DEFAULT 0,
    scraped_at    TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id        INTEGER NOT NULL REFERENCES batches(id),
    item_id         TEXT    NOT NULL DEFAULT '',
    name            TEXT    NOT NULL,
    shop_name       TEXT    NOT NULL DEFAULT '',
    affiliate_link  TEXT    NOT NULL DEFAULT '',
    image_urls      TEXT    NOT NULL DEFAULT '[]',
    commission_rate REAL,
    sales_count     INTEGER,
    category        TEXT    NOT NULL DEFAULT '',
    price_range     TEXT    NOT NULL DEFAULT '',
    rating          REAL,
    review_count    INTEGER,
    product_type    TEXT    NOT NULL DEFAULT '',
    scraped_at      TEXT    NOT NULL,

    UNIQUE(batch_id, item_id)
);

CREATE INDEX IF NOT EXISTS idx_products_batch ON products(batch_id);
CREATE INDEX IF NOT EXISTS idx_products_item  ON products(item_id);

CREATE TABLE IF NOT EXISTS posts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id      INTEGER NOT NULL REFERENCES products(id),
    platform        TEXT    NOT NULL DEFAULT 'facebook',
    caption         TEXT    NOT NULL DEFAULT '',
    affiliate_link  TEXT    NOT NULL DEFAULT '',
    sub_id          TEXT    NOT NULL DEFAULT '',
    image_paths     TEXT    NOT NULL DEFAULT '[]',
    status          TEXT    NOT NULL DEFAULT 'draft',
    posted_at       TEXT,
    fb_post_id      TEXT    NOT NULL DEFAULT '',
    created_at      TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS post_stats (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id     INTEGER NOT NULL REFERENCES posts(id),
    clicks      INTEGER NOT NULL DEFAULT 0,
    orders      INTEGER NOT NULL DEFAULT 0,
    commission  REAL    NOT NULL DEFAULT 0,
    reach       INTEGER NOT NULL DEFAULT 0,
    engagement  INTEGER NOT NULL DEFAULT 0,
    views       INTEGER,
    followers_gained INTEGER,
    source_note TEXT    NOT NULL DEFAULT '',
    recorded_at TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_posts_product ON posts(product_id);
CREATE INDEX IF NOT EXISTS idx_posts_status   ON posts(status);
CREATE INDEX IF NOT EXISTS idx_post_stats_post ON post_stats(post_id);
"""
