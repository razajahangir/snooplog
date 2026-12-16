-- Live default agent rules, inherited by every board unless it stores an override.
CREATE TABLE default_rule_set (
  id         INTEGER PRIMARY KEY CHECK (id = 1),
  markdown   TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

ALTER TABLE boards ADD COLUMN rule_set TEXT;
