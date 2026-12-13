-- Snooplog schema. Ids are UUIDv7 text, timestamps are ISO-8601 UTC text.
-- The 17 tables from docs/data-contract.md, plus `sessions` for the login cookie.

CREATE TABLE users (
  id         TEXT PRIMARY KEY,
  email      TEXT NOT NULL UNIQUE,
  name       TEXT NOT NULL,
  avatar_url TEXT
);

-- One row per signed-in browser. The cookie holds only this id (signed).
CREATE TABLE sessions (
  id         TEXT PRIMARY KEY,
  user_id    TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL
);

-- Humans and agents share one table so comments, claims and events point at one thing.
CREATE TABLE actors (
  id       TEXT PRIMARY KEY,
  name     TEXT NOT NULL,
  kind     TEXT NOT NULL CHECK (kind IN ('human', 'agent')),
  initials TEXT NOT NULL,
  user_id  TEXT REFERENCES users(id)
);

CREATE TABLE boards (
  id                    TEXT PRIMARY KEY,
  name                  TEXT NOT NULL,
  key_prefix            TEXT NOT NULL UNIQUE,
  background            TEXT NOT NULL,
  theme_id              TEXT NOT NULL,
  background_image      TEXT,
  allow_backlog_to_todo INTEGER NOT NULL DEFAULT 0,
  owner_id              TEXT NOT NULL REFERENCES users(id),
  next_card_number      INTEGER NOT NULL DEFAULT 1,
  created_at            TEXT NOT NULL
);

CREATE TABLE labels (
  id       TEXT PRIMARY KEY,
  board_id TEXT NOT NULL REFERENCES boards(id) ON DELETE CASCADE,
  name     TEXT NOT NULL,
  color    TEXT NOT NULL CHECK (color IN ('blue', 'purple', 'green', 'orange', 'red', 'pink', 'gray')),
  UNIQUE (board_id, name)
);

CREATE TABLE modules (
  id       TEXT PRIMARY KEY,
  board_id TEXT NOT NULL REFERENCES boards(id) ON DELETE CASCADE,
  name     TEXT NOT NULL,
  color    TEXT NOT NULL,
  ord      INTEGER NOT NULL,
  UNIQUE (board_id, name COLLATE NOCASE)
);

CREATE TABLE api_keys (
  id           TEXT PRIMARY KEY,
  board_id     TEXT NOT NULL REFERENCES boards(id) ON DELETE CASCADE,
  actor_id     TEXT NOT NULL REFERENCES actors(id),
  name         TEXT NOT NULL,
  key_hash     TEXT NOT NULL UNIQUE,
  last4        TEXT NOT NULL,
  all_labels   INTEGER NOT NULL DEFAULT 1,
  last_used_at TEXT,
  revoked_at   TEXT,
  created_at   TEXT NOT NULL
);

CREATE TABLE api_key_labels (
  api_key_id TEXT NOT NULL REFERENCES api_keys(id) ON DELETE CASCADE,
  label_id   TEXT NOT NULL REFERENCES labels(id) ON DELETE CASCADE,
  PRIMARY KEY (api_key_id, label_id)
);

CREATE TABLE cards (
  id               TEXT PRIMARY KEY,
  board_id         TEXT NOT NULL REFERENCES boards(id) ON DELETE CASCADE,
  key              TEXT NOT NULL,
  status           TEXT NOT NULL CHECK (status IN ('backlog', 'todo', 'in_progress', 'blocked', 'review', 'done')),
  title            TEXT NOT NULL,
  description      TEXT NOT NULL DEFAULT '',
  module_id        TEXT REFERENCES modules(id) ON DELETE SET NULL,
  claimed_by       TEXT REFERENCES actors(id),
  claimed_at       TEXT,
  branch           TEXT,
  plan_section_id  TEXT,
  idempotency_key  TEXT,
  position         REAL NOT NULL,
  tokens_estimate  INTEGER,  -- not returned by the API for now
  tokens_used      INTEGER,  -- not returned by the API for now
  created_at       TEXT NOT NULL,
  UNIQUE (board_id, key),
  UNIQUE (board_id, idempotency_key)
);

CREATE TABLE card_labels (
  card_id  TEXT NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
  label_id TEXT NOT NULL REFERENCES labels(id) ON DELETE CASCADE,
  PRIMARY KEY (card_id, label_id)
);

CREATE TABLE acceptance_items (
  id      TEXT PRIMARY KEY,
  card_id TEXT NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
  text    TEXT NOT NULL,
  ord     INTEGER NOT NULL,
  done    INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE card_links (
  id      TEXT PRIMARY KEY,
  card_id TEXT NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
  label   TEXT NOT NULL,
  url     TEXT NOT NULL CHECK (url LIKE 'http://%' OR url LIKE 'https://%')
);

CREATE TABLE card_dependencies (
  card_id            TEXT NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
  depends_on_card_id TEXT NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
  PRIMARY KEY (card_id, depends_on_card_id),
  CHECK (card_id <> depends_on_card_id)
);

CREATE TABLE comments (
  id          TEXT PRIMARY KEY,
  card_id     TEXT NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
  actor_id    TEXT NOT NULL REFERENCES actors(id),
  body        TEXT NOT NULL,
  kind        TEXT NOT NULL CHECK (kind IN ('message', 'blocker', 'decision')),
  reason      TEXT,
  resolved_at TEXT,
  resolved_by TEXT REFERENCES actors(id),
  created_at  TEXT NOT NULL
);

-- Append-only trail. No foreign key on card_id/comment_id so history survives deletes.
CREATE TABLE events (
  id         TEXT PRIMARY KEY,
  board_id   TEXT NOT NULL REFERENCES boards(id) ON DELETE CASCADE,
  card_id    TEXT,
  comment_id TEXT,
  actor_id   TEXT NOT NULL REFERENCES actors(id),
  type       TEXT NOT NULL,
  at         TEXT NOT NULL,
  summary    TEXT NOT NULL,
  reason     TEXT,
  detail     TEXT,
  version    INTEGER
);

CREATE TABLE plan_versions (
  board_id   TEXT NOT NULL REFERENCES boards(id) ON DELETE CASCADE,
  version    INTEGER NOT NULL,
  author_id  TEXT NOT NULL REFERENCES actors(id),
  hint       TEXT NOT NULL,
  markdown   TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (board_id, version)
);

CREATE TABLE plan_version_technologies (
  board_id   TEXT NOT NULL,
  version    INTEGER NOT NULL,
  position   INTEGER NOT NULL,
  name       TEXT NOT NULL,
  category   TEXT NOT NULL,
  catalog_id TEXT,
  why        TEXT,
  PRIMARY KEY (board_id, version, position),
  FOREIGN KEY (board_id, version) REFERENCES plan_versions(board_id, version) ON DELETE CASCADE
);

-- card_id NULL is the row that tracks the last plan version a key has seen.
CREATE TABLE read_cursors (
  api_key_id        TEXT NOT NULL REFERENCES api_keys(id) ON DELETE CASCADE,
  card_id           TEXT REFERENCES cards(id) ON DELETE CASCADE,
  last_comment_id   TEXT,
  last_plan_version INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX read_cursors_key_card ON read_cursors (api_key_id, ifnull(card_id, ''));

CREATE INDEX cards_board_status_position ON cards (board_id, status, position);
CREATE INDEX comments_card_created ON comments (card_id, created_at);
CREATE INDEX events_board_at ON events (board_id, at DESC);
CREATE INDEX events_card_at ON events (card_id, at DESC);
CREATE INDEX api_keys_key_hash ON api_keys (key_hash);
