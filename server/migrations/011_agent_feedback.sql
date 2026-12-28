-- Compact agent workflow: Later / Owner's task marks, check notes, review line, rule hints, update cursor.
ALTER TABLE cards ADD COLUMN later INTEGER NOT NULL DEFAULT 0;
ALTER TABLE cards ADD COLUMN owner_task INTEGER NOT NULL DEFAULT 0;
ALTER TABLE cards ADD COLUMN review_note TEXT;
ALTER TABLE cards ADD COLUMN review_url TEXT;
ALTER TABLE acceptance_items ADD COLUMN note TEXT;
ALTER TABLE boards ADD COLUMN rule_set_hint TEXT NOT NULL DEFAULT '';
ALTER TABLE read_cursors ADD COLUMN last_event_at TEXT;
ALTER TABLE read_cursors ADD COLUMN last_event_id TEXT;
