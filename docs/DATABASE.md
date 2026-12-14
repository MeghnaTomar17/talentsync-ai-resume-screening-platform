# Database

PostgreSQL through SQLAlchemy 2.0 and Alembic migrations (`migrations/`). PostgreSQL 16 was used in recorded integration verification; see dated run records before interpreting that as a current compatibility guarantee.
The URL comes from `DATABASE_URL`; it is never stored in `alembic.ini`.
SQLite is used only by the automated tests; the same migrations build both.

## Tables (migrations `0001`–`0005`)

| Table | Purpose | Key columns / constraints |
|---|---|---|
| `users` | Accounts | `email` unique, stored lower-case; `target_role` (candidates, optional, 0002); nullable `password_hash` (Argon2id when password auth is used); `role` ∈ {candidate, recruiter}; `status` ∈ {active, deactivated}; `organization` (recruiters, optional); `last_login_at` |
| `user_sessions` | Server-side sessions | `token_hash` = SHA-256 of the cookie token (unique; the token itself is never stored); `expires_at`; `revoked_at`; `auth_method` (`password` or `google`) |
| `google_identities` (0005) | Google OIDC identity mapping | `subject` (Google stable `sub`, unique); `user_id` unique and CASCADE; no Google access/refresh token is persisted |
| `google_oauth_pending` (0005) | Short-lived first-time onboarding state | Verified `subject`, normalized email, display name, hashed one-time token and expiry; deleted on completion or expiry |
| `resumes` | A candidate's resume document | `owner_id` → users (CASCADE); `display_name` (client filename, display only) |
| `resume_versions` | One uploaded file of a resume (immutable) | unique (`resume_id`, `version_number`); `storage_key` (generated, unique); `content_hash` (SHA-256); `file_size`; `parse_status`; `parser_version`; `extracted_text`; `extraction_metadata` (JSON) |
| `analyses` | Immutable analysis result | `owner_id`; `resume_version_id` → resume_versions (CASCADE); `job_title`, `job_description` (only when supplied by the user), `job_source`; score columns; `scoring_version`, `extractor_version`, `vocabulary_version`, `retrieval_method`, `semantic_method`; full `result` JSON |
| `extracted_skills` | Skills of an analysis, with evidence | `analysis_id` (CASCADE); `skill`, `category`, `method`, `section`, `evidence`, `evidence_type` |
| `consent_records` | Append-only consent log | `user_id` (CASCADE); `purpose` ∈ {gemini_resume_feedback, gemini_career_roadmap}; `decision` ∈ {granted, withdrawn}; `policy_version`; `created_at`. The latest row per (user, purpose) is the current decision |
| `audit_events` | Security-relevant actions | `actor_id` → users (SET NULL); `action`; `resource_type/id`; `details` JSON — never resume text, passwords or tokens |

| `jobs` (0003) | Recruiter job | `owner_id` → users (CASCADE); `title`, `organization`, `description` (original text); `required_skills`, `preferred_skills`, `responsibilities` (JSON lists, recruiter-confirmed); `min/max_experience_years`, `role_level`, `location`, `work_mode` ∈ {onsite, hybrid, remote}; `status` ∈ {draft, open, paused, closed}; `requirements_version` (bumped when title/description/skills change); `extraction` (parser suggestions + parser version); `closed_at` |
| `screening_batches` (0003) | One upload of resumes for a job | `owner_id`, `job_id` (CASCADE); `status` (completed / completed_with_errors / failed); file, parsed, failed, duplicate counts |
| `screening_candidates` (0003) | One uploaded resume in a job (recruiter's copy, not linked to candidate accounts) | `job_id`, `batch_id`, `owner_id` (CASCADE); `label` (filename, display only); `storage_key` (parsed files only); `content_hash` unique per job (duplicates are not stored twice); `parse_status` ∈ {parsed, failed} + `error_code/message`; `extracted_text`, `extraction_metadata`; score columns + full `result` JSON; `scored_requirements_version` (stale detection), scoring/extractor/vocabulary versions |
| `saved_ai_artifacts` (0004) | Immutable generated feedback/roadmap content plus mutable progress | `owner_id` and `analysis_id` cascade on account/analysis deletion; `kind`, versioned `payload` JSON with stable UUIDs for checklist entries, `progress` JSON, model/schema version and timestamps; multiple generations per analysis are retained |

Profile fields live on `users` (no separate profile tables). Job status changes are kept in `audit_events` (`job_status_changed`).

## Ownership rules

- Every candidate query filters on the authenticated user's id (`owner_id`), never on an id sent by the client.
- Another user's resume or analysis is reported as **404**, so ids cannot be probed.
- Recruiters cannot read candidate resumes, analyses or consents (403 by role).
- Recruiter queries filter on the recruiter's id: another recruiter's job, batch or candidate is 404. A candidate id is only found through its own job.

## Versioning and history

- Uploading a new version never changes earlier versions or their analyses.
- An analysis stores the resume version id and the scoring, extractor and vocabulary versions, so a historical score can be explained even after the code changes.

## Deletion behaviour

| Action | Effect |
|---|---|
| Delete an analysis | Removes the analysis and its extracted skills |
| Delete a resume | Removes all versions, their stored PDF files, extracted text, and every analysis made from them |
| Remove a screening candidate | Removes the row, its stored file, text and scores |
| Delete a job | Removes the job, its batches, candidates and their stored files |
| Delete the account (`DELETE /auth/me`) | Password accounts require current password; passwordless Google accounts require a session created by Google sign-in within five minutes. Removes user, identities, sessions and owned data; audit events keep only the action with actor set to NULL |

Files are removed from storage after the database transaction commits. If a file deletion fails it is left orphaned on disk (logged); see "Retention" below.

## Retention

User data stays until the user deletes it (or the account). `python -m backend.maintenance purge` deletes ended sessions after `SESSION_RETENTION_DAYS` (30) and audit events after `AUDIT_RETENTION_DAYS` (365); `python -m backend.maintenance check-storage --delete-orphans` removes files that no `resume_versions` / `screening_candidates` row references. Schedule and table: [OPERATIONS.md](OPERATIONS.md) §3.

## Migrations

```powershell
alembic upgrade head        # create/upgrade the schema
alembic current             # show the applied revision
alembic downgrade -1        # undo the last migration (destroys data in removed tables)
alembic revision --autogenerate -m "describe the change"   # after editing backend/db/models.py; review the generated file
```

Migration 0005 makes `users.password_hash` nullable without rewriting existing values, tags sessions with their authentication method, and creates Google identity and one-time onboarding tables. It refuses downgrade while passwordless users exist. The migration compatibility test upgrades an isolated legacy SQLite database containing a user and session and verifies both records survive with existing sessions classified as password sessions. Never use the production database for this test. The earlier 0001–0004 PostgreSQL application record is historical and does not mean migration 0005 has been applied in production.

## Backup and restore

```powershell
python -m backend.maintenance backup --out backups
python -m backend.maintenance restore backups\talentsync-YYYYMMDD-HHMMSS --yes
```

The backup holds the `pg_dump` (custom format), all stored PDFs (the database references files by `storage_key`) and a manifest with checksums and row counts; restore verifies the checksums first and the row counts afterwards. Details: [OPERATIONS.md](OPERATIONS.md). Take a backup before any destructive migration. Restore drill: PostgreSQL 16, 2026-11-29 (ENGINEERING_LOG), also automated in `tests/test_hardening.py`.
