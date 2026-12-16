-- Per-board rule-set generation, so agents can be told once when rules change.
ALTER TABLE default_rule_set ADD COLUMN version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE boards ADD COLUMN rule_set_version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE read_cursors ADD COLUMN last_rule_set_version INTEGER NOT NULL DEFAULT 0;
