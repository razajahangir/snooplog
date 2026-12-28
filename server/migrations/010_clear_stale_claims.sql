-- Claims only apply while a card is In progress or Blocked. Older boards kept
-- claims after a move to Review, which locked the card for humans.
UPDATE cards
SET claimed_by = NULL, claimed_at = NULL
WHERE claimed_by IS NOT NULL
  AND status NOT IN ('in_progress', 'blocked');
