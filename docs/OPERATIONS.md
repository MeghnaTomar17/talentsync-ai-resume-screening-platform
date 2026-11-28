# Operations: backups, retention and monitoring

All commands run from the repository root with the virtual environment active and `.env` configured. They use the same `DATABASE_URL` and `STORAGE_DIR` as the API.

## 1. Backup

```powershell
python -m backend.maintenance backup --out backups
```

Creates `backups\talentsync-YYYYMMDD-HHMMSS\` with:

- `database.dump` — `pg_dump` custom format (all tables, no ownership);
- `storage.zip` — every stored resume PDF;
- `manifest.json` — time, app version, Alembic revision, row counts, file count and SHA-256 of both files.

`pg_dump` comes with PostgreSQL. If it is not on PATH: `$env:PG_BIN = "C:\Program Files\PostgreSQL\16\bin"`. The database password is passed to `pg_dump` in the environment, not on the command line.

**A backup contains every resume.** Keep it as private as the database: an encrypted disk or encrypted off-site storage, never in the repository (`backups/` is in `.gitignore`), never e-mailed.

Suggested schedule: daily, keep 7 daily + 4 weekly copies, and delete older ones. Deleting a user's data in the app does not remove it from existing backups; it disappears when those backups are deleted (so keep the retention short).

Windows Task Scheduler example (daily 02:30; adjust paths):

```powershell
$action = New-ScheduledTaskAction -Execute "C:\talentsync\.venv\Scripts\python.exe" `
  -Argument "-m backend.maintenance backup --out D:\talentsync-backups" -WorkingDirectory "C:\talentsync"
$trigger = New-ScheduledTaskTrigger -Daily -At 2:30am
Register-ScheduledTask -TaskName "TalentSync backup" -Action $action -Trigger $trigger
```

## 2. Restore

Stop the API first, then:

```powershell
python -m backend.maintenance restore backups\talentsync-YYYYMMDD-HHMMSS --yes
python -m backend.maintenance check-storage
alembic current
```

- Without `--yes` nothing happens (the database contents are **replaced**).
- Checksums are verified first; a changed or incomplete backup is refused and nothing is restored.
- The database is restored in one transaction (`pg_restore --clean --if-exists --single-transaction`), then the PDFs are written back to `STORAGE_DIR` (archive names are validated like any storage key).
- The command prints the restored row counts and exits with code 0 only if they and the Alembic revision match the manifest.
- If the backup is older than the code, run `alembic upgrade head` afterwards.

Restoring onto a new machine: create the empty database and user (LOCAL_SETUP.md §3), set `.env`, then run the restore (no `alembic upgrade` needed before it).

The drill was run on PostgreSQL 16 on 2026-11-29 (ENGINEERING_LOG) and is repeated by `tests/test_hardening.py::test_backup_and_restore_round_trip` whenever the suite runs on PostgreSQL with `pg_dump` available.

## 3. Retention

```powershell
python -m backend.maintenance purge --dry-run     # show what would be deleted
python -m backend.maintenance purge
```

| Data | Kept until |
|---|---|
| Resumes, versions, files, analyses | The user deletes them or the account |
| Jobs, screening candidates and their files | The recruiter deletes them or the account |
| Consent records | Account deletion (they are the record of what the user agreed to) |
| Sessions | Deleted `SESSION_RETENTION_DAYS` (30) after they expired or were signed out |
| Audit events | Deleted after `AUDIT_RETENTION_DAYS` (365); on account deletion the actor link is removed immediately |
| Logs | Rotated: 5 files × 1 MB |
| Backups | Operator's schedule (§1) |

Run `purge` daily or weekly (same Task Scheduler pattern as above with `-m backend.maintenance purge`).

## 4. Storage consistency

```powershell
python -m backend.maintenance check-storage                    # exit code 1 if referenced files are missing
python -m backend.maintenance check-storage --delete-orphans   # also remove files no record points to
```

Orphans can appear if the process stops between saving a file and committing its database row. They are personal data nobody can see or delete in the app, so delete them.

## 5. Monitoring

| Check | How | Healthy |
|---|---|---|
| Process alive | `GET /health` | 200, `status: alive` |
| Dependencies | `GET /ready?check=true` | `status: ready` (`degraded` = FAISS unavailable, keyword matching in use; `not_ready` = database down or not migrated) |
| Errors | Log lines `unhandled_error id=…` and `handled_error … status=5xx` | none |
| Load | `processing_time=` on each `request` log line | analyses ≈ 1 s on a 2-core machine |

Every response has an `X-Request-ID` header; the same id is on its log line (`request id=…`). Ask users for that id (browser developer tools → Network) instead of their resume when investigating a problem.

Logs never contain resume text, file names, passwords, tokens or AI prompts.

## 6. Load check

```powershell
python scripts\load_check.py --base http://localhost:8000
```

Four concurrent candidates upload a resume and run six analyses each; prints p50/p95 latencies and exits 1 on any error. Results are recorded in ENGINEERING_LOG.
