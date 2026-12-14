# Operations: backups, retention and monitoring

All commands run from the repository root with the virtual environment active and `.env` configured. They use the same `DATABASE_URL` and `STORAGE_DIR` as the API.

TalentSync is owner-reported as deployed on Azure/Vercel with Neon PostgreSQL; see the [deployment and manual smoke-test record](DEPLOYMENT.md). The restart persistence observation validates container restart only. It does not prove a scheduled backup, off-host retention, or disaster-recovery readiness. A deployment operator should verify a current encrypted off-host backup and conduct restore drills only against a disposable database and isolated storage directory. Never use the production database for a restore test.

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

### Owner-only aggregate usage report

The optional `scripts/usage_metrics.py` utility runs locally inside the API container and prints aggregate counts only. It is not an API route and does not export account identifiers, filenames, resume text, or event rows. Before using the report for adoption claims, add every developer/operator and smoke-test account email to `TALENTSYNC_METRICS_EXCLUDE_EMAILS` in the private `.env.production` file (comma-separated; reserved `example.*`, `.test`, and `.invalid` domains are excluded automatically), then recreate the API container so it receives the value:

```bash
docker compose -f compose.production.yaml up -d --force-recreate api
docker compose -f compose.production.yaml exec api python -m scripts.usage_metrics --active-days 30 --confirm-internal-exclusions
```

The report marks adoption counts invalid unless the operator configures explicit internal-email exclusions and passes `--confirm-internal-exclusions`; the flag is an operator assertion that this private list is complete. Reserved test domains are excluded automatically, but the script cannot infer other synthetic accounts. Current registered-account totals describe retained accounts, while event totals cover only the configured audit window (normally 365 days) and successful logins define active accounts. Saved analyses, created jobs, upload events, parsed batch files/retries, and persisted Gemini outputs are counted from distinct action records; rescores and provider-internal retries do not inflate these measures. Gemini legacy/stateless requests are excluded from saved-output counts. Request-log status totals are operational only: request logs contain no actor identity, so synthetic traffic cannot be attributed reliably, and absent/rotated logs are reported as unavailable rather than zero usage. Do not publish those totals as user adoption.

## 6. Load check

```powershell
python scripts\load_check.py --base http://localhost:8000
```

Four concurrent candidates upload a resume and run six analyses each; prints p50/p95 latencies and exits 1 on any error. Results are recorded in ENGINEERING_LOG.

## 7. Linux Compose operations

The production Compose configuration stores files, model/NLTK caches, application logs, backups, and Caddy certificates in named volumes. Keep the VM data disk encrypted and restrict Docker/SSH administration. A named Docker volume is persistent across container replacement, but is not itself an off-site backup.

```bash
docker compose -f compose.production.yaml ps
docker compose -f compose.production.yaml logs --tail=100 api caddy
docker compose -f compose.production.yaml exec api python -m backend.maintenance check-storage
docker compose -f compose.production.yaml exec api python -m backend.maintenance purge --dry-run
docker compose -f compose.production.yaml exec api python -m backend.maintenance backup --out /var/backups/talentsync
docker stats --no-stream
df -h
```

Review `purge --dry-run` before scheduling the actual purge; it deletes ended sessions and old audit events only. Resume files that are orphaned from their DB references require an explicit `check-storage --delete-orphans` operation after review. Monitor free volume space because application-level storage quotas are not implemented.

Backups include the full PostgreSQL dump and resume PDFs and are written to the private `talentsync-backups` volume. Copy them to an encrypted, access-controlled off-host destination on a defined schedule, and expire old copies according to the privacy notice. A user's in-app deletion cannot erase copies already made. Do not restore into the production DB as a test: restore drills must use a disposable Neon branch/database or isolated PostgreSQL instance and a separate empty storage volume. `restore --yes` replaces database contents.

The existing `scripts/load_check.py` reads `sample_resume/sample.pdf`; that file is part of the public tracked repository and has not been verified as synthetic. Do not run that helper against a public service. For production checks, use only a generated synthetic PDF and synthetic accounts; see `docs/DEPLOYMENT.md`.

## 8. Backup, recovery, and image rollback (Linux)

Before a release or migration, create a named backup in the persistent private backup volume. This contains the database and uploaded PDFs; copy it promptly to an encrypted, access-controlled off-host location and retain it only for the documented backup window:

```bash
STAMP="$(date -u +%Y%m%d-%H%M%S)"
docker compose -f compose.production.yaml exec api \
  python -m backend.maintenance backup --out /var/backups/talentsync
docker compose -f compose.production.yaml exec api ls -1 /var/backups/talentsync
# Replace BACKUP_DIR with the exact directory printed above.
docker compose -f compose.production.yaml cp \
  "api:/var/backups/talentsync/BACKUP_DIR" "/secure/off-host/location/talentsync-$STAMP"
```

For a **restore drill only**, use a disposable Neon branch/database and an isolated temporary file destination. Enter that branch's direct URL at the prompt; the test restores schema/data and extracts PDFs under `/tmp/restore-test`, not production storage:

```bash
read -rsp 'Disposable Neon direct DATABASE_URL: ' DATABASE_URL; printf '\n'
export DATABASE_URL
docker compose -f compose.production.yaml run --rm --no-deps \
  -e DATABASE_URL -e STORAGE_DIR=/tmp/restore-test api \
  python -m backend.maintenance restore /var/backups/talentsync/BACKUP_DIR --yes
unset DATABASE_URL
```

The restore command replaces the target database. Do not substitute the production URL for this drill. For an actual incident restore, stop API traffic, take and retain a fresh backup if the database remains readable, confirm the exact destination/backup with the owner, and follow `backend.maintenance restore` only as a deliberate recovery action. An image rollback alone does not roll back schema changes.

For an application-only rollback after preserving the currently running API image and before rebuilding, tag its image ID. This is available only after the first image has been built; first deployment has no previous application image to roll back to:

```bash
STAMP="$(date -u +%Y%m%d-%H%M%S)"
OLD_IMAGE="$(docker compose -f compose.production.yaml images -q api | head -n 1)"
test -n "$OLD_IMAGE" && docker image tag "$OLD_IMAGE" "talentsync-api:rollback-$STAMP"
```

After verifying a new deployment, retain the rollback tag for the chosen release window. To restore that application image (use the recorded stamp):

```bash
docker image tag "talentsync-api:rollback-$STAMP" talentsync-production-api:latest
docker compose -f compose.production.yaml up -d --no-build api caddy
docker compose -f compose.production.yaml ps
curl --fail --silent --show-error https://api.talentsync.meghnatomar.live/health
```

This restores application code only. If the release applied a schema migration, an older image may not work with the migrated schema; the current project has no automatic database rollback. Keep the pre-migration backup and use the reviewed Alembic downgrade or a restore only under a deliberate recovery plan. Never restore over production as a test. A restore replaces the target database contents; stop the API, verify the destination and backup twice, and require owner confirmation. For a restore drill, use a disposable Neon branch/database and an empty isolated storage directory. The full procedure and confirmation switch are in `backend/maintenance.py` and `docs/OPERATIONS.md` §2.
