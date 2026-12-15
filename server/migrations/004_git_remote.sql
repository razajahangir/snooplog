-- Optional git remote used to verify card branch names with `git ls-remote`.
ALTER TABLE boards ADD COLUMN git_remote TEXT;
