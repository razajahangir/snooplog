-- Agents cannot move a card to To do. The board toggle no longer changes that.
ALTER TABLE boards DROP COLUMN allow_backlog_to_todo;
