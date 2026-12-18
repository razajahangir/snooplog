-- One rule set per board, plus whether agents pull plan updates automatically.
ALTER TABLE boards ADD COLUMN agent_auto_pull INTEGER NOT NULL DEFAULT 1;

DROP TABLE IF EXISTS user_default_rule_sets;
DROP TABLE IF EXISTS default_rule_set;
