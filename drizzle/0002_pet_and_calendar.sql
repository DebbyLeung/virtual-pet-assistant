DROP TABLE entries;
--> statement-breakpoint
DROP TABLE entry_details;
--> statement-breakpoint
CREATE TABLE pet_state (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL DEFAULT 'Mochi',
  affection INTEGER NOT NULL DEFAULT 0,
  pats INTEGER NOT NULL DEFAULT 0,
  carrots INTEGER NOT NULL DEFAULT 0,
  plays INTEGER NOT NULL DEFAULT 0,
  updated_at INTEGER NOT NULL DEFAULT 0
);
--> statement-breakpoint
CREATE TABLE calendar_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  start_iso TEXT NOT NULL,
  end_iso TEXT NOT NULL,
  all_day INTEGER NOT NULL DEFAULT 0,
  location TEXT NOT NULL DEFAULT '',
  calendar_name TEXT NOT NULL DEFAULT '',
  sort_ms INTEGER NOT NULL DEFAULT 0
);
--> statement-breakpoint
CREATE TABLE sync_state (
  id INTEGER PRIMARY KEY,
  last_sync_at INTEGER,
  last_error TEXT
);
--> statement-breakpoint
CREATE TABLE chat_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  role TEXT NOT NULL,
  text TEXT NOT NULL,
  created_at INTEGER NOT NULL
);
--> statement-breakpoint
INSERT INTO pet_state (id, name, affection, pats, carrots, plays, updated_at) VALUES (1, 'Mochi', 0, 0, 0, 0, 0);
--> statement-breakpoint
INSERT INTO sync_state (id, last_sync_at, last_error) VALUES (1, NULL, NULL);
