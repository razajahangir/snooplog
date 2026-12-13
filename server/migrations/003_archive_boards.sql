-- An archived board is hidden from the board list but keeps all its data. NULL means active.
ALTER TABLE boards ADD COLUMN archived_at TEXT;
