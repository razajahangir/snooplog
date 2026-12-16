-- Default agent rules are per user, not a global singleton (blocks cross-tenant overwrite).
CREATE TABLE user_default_rule_sets (
  user_id    TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  markdown   TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  version    INTEGER NOT NULL DEFAULT 1
);

-- Retire the shared row so it can no longer affect every tenant.
DROP TABLE IF EXISTS default_rule_set;
