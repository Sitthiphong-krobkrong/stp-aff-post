-- snapshot ถูกเขียนทับทั้งก้อนทุกครั้งที่ sync (Mac เป็น source of truth)
CREATE TABLE IF NOT EXISTS posts (
  folder TEXT PRIMARY KEY,
  date TEXT NOT NULL,
  slot TEXT NOT NULL,
  status TEXT NOT NULL,           -- ready | scheduled | published
  item_id TEXT, name TEXT, variant TEXT, sub_id TEXT, hook TEXT,
  clicks_real INTEGER NOT NULL DEFAULT 0,
  clicks_total INTEGER NOT NULL DEFAULT 0,
  views INTEGER, reactions INTEGER, comments INTEGER
);
CREATE INDEX IF NOT EXISTS idx_posts_date ON posts(date, slot);

CREATE TABLE IF NOT EXISTS usage (
  day TEXT PRIMARY KEY,
  claude_tokens INTEGER NOT NULL DEFAULT 0,
  claude_active_min INTEGER NOT NULL DEFAULT 0,
  script_min REAL NOT NULL DEFAULT 0,
  script_runs INTEGER NOT NULL DEFAULT 0,
  codex_tokens INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS jobs (
  job TEXT PRIMARY KEY,
  last_run TEXT, age_h REAL,
  ok INTEGER NOT NULL DEFAULT 0
);

-- key/value: generated_at, synced_at, click_kinds (json), sub_clicks (json)
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
