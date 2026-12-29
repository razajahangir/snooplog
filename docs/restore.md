# Backing up and restoring the database

There are two ways back:

| | Goes back to | Use it when |
| --- | --- | --- |
| Turso point-in-time recovery | Any moment in the last 24 hours on Turso's free plan, longer on paid plans | A recent mistake or bad release |
| Our own daily backup | The moment of the backup | The problem is older, or the Turso database or account is gone |

Both restore into a **new** database. The live one stays as it is until you switch, so a restore that goes wrong costs nothing.

## Daily backup

Run this from cron on a computer you control:

```bash
cd server
BACKUP_DATABASE_URL=libsql://... BACKUP_AUTH_TOKEN=... \
  uv run python -m scripts.turso_backup backup ~/snooplog-backups
```

It copies every table from one moment, checks the copy, writes a file only you can read, and deletes its own backups older than 30 days (`--keep-days`). It prints `FAILED` and exits with 1 if anything is wrong, so have cron tell you about failures.

Backups contain email addresses. Keep them off shared drives, and never run this in GitHub Actions: the repository is public. Keep the token in a file only you can read, not in the crontab.

## Restore from our backup

1. Create a new, empty database in the region the server runs in, and a token for it.
2. Fill it. The tool refuses a database that already has tables, and compares every table's row count at the end.

   ```bash
   cd server
   RESTORE_DATABASE_URL=libsql://... RESTORE_AUTH_TOKEN=... \
     uv run python -m scripts.turso_backup restore ~/snooplog-backups/snooplog-<date>.db.gz
   ```

3. Switch over, as below.

## Restore with Turso's point-in-time recovery

1. Create a new database from the old one at the moment you want, following [Turso's guide](https://docs.turso.tech/features/point-in-time-recovery).
2. Create a token for the new database.
3. Switch over, as below.

## Switch over

1. In Render, set `DATABASE_URL` and `DATABASE_AUTH_TOKEN` to the new database and let the service restart.
2. Check that `https://app.snooplog.dev/api/health` answers 200, then sign in and look at a board.
3. Point the daily backup at the new database.
4. Keep the old database until you are sure, then delete it.

Accounts deleted after the backup was made come back with it. Delete them again.

## Practise

Restore the latest backup into a throwaway database every few months. A backup that has never been restored is only a hope.
