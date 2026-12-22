CREATE TABLE usage_state (
  id INTEGER PRIMARY KEY,
  weekly_pct REAL,
  extra_pct REAL,
  extra_remaining TEXT NOT NULL DEFAULT '',
  reset_at INTEGER,
  checked_at INTEGER,
  last_error TEXT
);
