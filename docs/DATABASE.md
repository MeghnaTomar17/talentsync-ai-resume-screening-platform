# Database

PostgreSQL (16 tested) through SQLAlchemy 2.0 and Alembic migrations (`migrations/`).
The URL comes from `DATABASE_URL`; it is never stored in `alembic.ini`.
SQLite is used only by the automated tests; the same migrations build both.

## Tables (migration `0001`)

| Table | Purpose | Key columns / constraints |
|---|---|---|
| `users` | Accounts | `email` unique, stored lower-case; `password_hash` (Argon2id); `role` ∈ {candidate, recruiter}; `status` ∈ {active, deactivated}; `organization` (recruiters, optional); `last_login_at` |
| `user_sessions` | Server-side sessions | `token_hash` = SHA-256 of the cookie token (unique; the token itself is never stored); `expires_at`; `revoked_at` |
| `resumes` | A candidate's resume document | `owner_id` → users (CASCADE); `display_name` (client filename, display only) |
| `resume_versions` | One uploaded file of a resume (immutable) | unique (`resume_id`, `version_number`); `storage_key` (generated, unique); `content_hash` (SHA-256); `file_size`; `parse_status`; `parser_version`; `extracted_text`; `extraction_metadata` (JSON) |
| `analyses` | Immutable analysis result | `owner_id`; `resume_version_id` → resume_versions (CASCADE); `job_title`, `job_description` (only when supplied by the user), `job_source`; score columns; `scoring_version`, `extractor_version`, `vocabulary_version`, `retrieval_method`, `semantic_method`; full `result` JSON |
| `extracted_skills` | Skills of an analysis, with evidence | `analysis_id` (CASCADE); `skill`, `category`, `method`, `section`, `evidence`, `evidence_type` |
| `consent_records` | Append-only consent log | `user_id` (CASCADE); `purpose` ∈ {gemini_resume_feedback, gemini_career_roadmap}; `decision` ∈ {granted, withdrawn}; `policy_version`; `created_at`. The latest row per (user, purpose) is the current decision |
| `audit_events` | Security-relevant actions | `actor_id` → users (SET NULL); `action`; `resource_type/id`; `details` JSON — never resume text, passwords or tokens |

Not yet in the schema (later phases): recruiter jobs, screening batches, screening candidates, separate profile tables (profile fields live on `users`).

## Ownership rules

- Every candidate query filters on the authenticated user's id (`owner_id`), never on an id sent by the client.
- Another user's resume or analysis is reported as **404**, so ids cannot be probed.
- Recruiters cannot read candidate resumes, analyses or consents (403 by role).

## Versioning and history

- Uploading a new version never changes earlier versions or their analyses.
- An analysis stores the resume version id and the scoring, extractor and vocabulary versions, so a historical score can be explained even after the code changes.

## Deletion behaviour

| Action | Effect |
|---|---|
| Delete an analysis | Removes the analysis and its extracted skills |
| Delete a resume | Removes all versions, their stored PDF files, extracted text, and every analysis made from them |
| Delete the account (`DELETE /auth/me`, password required) | Removes the user, sessions, resumes, files, analyses and consent records; audit events keep only the action with the actor set to NULL |

Files are removed from storage after the database transaction commits. If a file deletion fails it is left orphaned on disk (logged); see "Retention" below.

## Retention

No automatic expiry is implemented yet. Data stays until the user deletes it. Recommended operational task: periodically delete files in `storage/resumes` that have no `resume_versions.storage_key` row (orphans). Retention periods are a product decision still to be made.

## Migrations

```powershell
alembic upgrade head        # create/upgrade the schema
alembic current             # show the applied revision
alembic downgrade -1        # undo the last migration (destroys data in removed tables)
alembic revision --autogenerate -m "describe the change"   # after editing backend/db/models.py; review the generated file
```

Verified on 2026-11-12: `upgrade head` → `downgrade base` → `upgrade head` on PostgreSQL 16 and SQLite; the test `test_models_match_the_migrations` fails if the ORM models and migrations drift apart.

## Backup and restore

```powershell
pg_dump -U talentsync -h localhost -F c -f talentsync-YYYYMMDD.dump talentsync
pg_restore -U talentsync -h localhost -d talentsync --clean talentsync-YYYYMMDD.dump
```

Back up the `storage/` folder together with the database (the database references files by `storage_key`).
Take a backup before any destructive migration. A restore drill has **not** been performed yet (Phase 7).
