# Security and Privacy

Status as of Phase 3 (2026-11-12). Items marked *later* are planned for Phase 6/7.

## Authentication

- Email + password accounts; passwords hashed with **Argon2id** (`argon2-cffi`), never stored or logged in plain text. Hashes are upgraded on sign-in if the library parameters change.
- Password policy: 10–128 characters, not highly repetitive, must not contain the email name.
- Sign-in failure returns the same message for an unknown email and a wrong password; a dummy hash check keeps timing similar.
- Registration with an existing email returns 409 (this reveals that the email is registered; unavoidable without email verification; mitigated by rate limiting).
- Sessions: a random 256-bit token in an **HttpOnly, SameSite=Lax** cookie (`ts_session`); `Secure` when `SESSION_COOKIE_SECURE=true` (required in production over HTTPS). Only the SHA-256 of the token is stored. Sessions expire after `SESSION_TTL_HOURS` (default 12) and are revoked on sign-out; "Sign out everywhere" revokes all of a user's sessions. Tokens are never placed in `localStorage`.
- Password reset: **not implemented** (no email service). The page says so.

## Authorization

- Enforced on the server (FastAPI dependencies in `backend/auth.py`); the React route guards are only for navigation.
- Roles: candidate (resumes, analyses, consent, AI features), recruiter (candidate screening). Unauthenticated users can reach only `/health`, `/ready`, `/auth/register` and `/auth/login`.
- Object level: queries always filter by the signed-in user's id; other users' objects return 404. Covered by `tests/test_persistence.py::test_users_cannot_access_each_others_data`.

## CSRF and CORS

- State-changing requests (POST/PUT/PATCH/DELETE) must include `X-Requested-With`; browsers cannot add it cross-site without a CORS preflight.
- CORS allows only the origins in `CORS_ORIGINS` (default `http://localhost:5173`, `http://127.0.0.1:5173`); the API refuses to start with `*`.

## Uploads and files

- PDF signature checked (not the extension or MIME type), size limit (`MAX_UPLOAD_MB`, default 5), page limit (`MAX_PDF_PAGES`, 10), encrypted and corrupted PDFs rejected, OCR limited to `MAX_OCR_PAGES` (5).
- Stored PDFs live under `STORAGE_DIR/resumes` with generated names; client filenames are display-only and never part of a path; storage keys are validated (no path traversal). Files are never served publicly; the owner can download their own file as an attachment.
- Working copies used during parsing are deleted in `finally`.
- *Later:* parser time limits.

## Logging

- Logs contain request method/path/status/time, counts and ids — not resume text, client filenames, passwords or tokens. Validation errors are logged and returned **without** the submitted values. Verified by `test_logs_contain_no_resume_content_or_filenames` and `test_validation_errors_do_not_echo_resume_text`.
- Unhandled errors return "Internal server error" without a traceback.

## Gemini consent (third-party AI)

- Resume data is sent to Google Gemini **only** after the user's explicit, purpose-specific consent:
  - `gemini_resume_feedback` — resume text with email addresses, phone numbers and links removed, detected skills, missing skills, target job title (or the start of the supplied description);
  - `gemini_career_roadmap` — skills, missing skills, target role and the optional experience level / learning goals the user types (never resume text).
- The consent notice lists what is and is not sent (`data_sent`, `data_not_sent` in `GET /consents`). Users can see every decision in Account & Privacy (`GET /consents/history`).
- Consent is unchecked by default, separate from sign-up, recorded with time, purpose, provider, decision and notice version (`CONSENT_POLICY_VERSION`). Changing the notice version requires new consent.
- Enforced on the server for every AI route (`/ai/*` and the legacy `/resume_feedback`, `/career_roadmap`); without consent the provider is not called (test: `test_ai_features_never_call_gemini_without_consent`).
- Withdrawal is recorded and blocks future requests. Data already sent is governed by Google's terms; TalentSync cannot delete it from Google and does not claim to.
- Gemini skill extraction (`enable_llm`) is rejected by the API.
- AI output never changes ATS scores or ranking.
- Consent is checked before any resume data is read for sending; a per-user daily limit (`AI_DAILY_LIMIT_PER_USER`, default 20) and the per-minute AI rate limit apply.
- One client (`backend/services/gemini_client.py`): key from the backend environment only, configurable model, timeout (`GEMINI_TIMEOUT_SECONDS`), one retry for transient errors and none for quota errors, JSON output validated with Pydantic (malformed output is discarded: `ai_output_invalid`), metadata-only logs (no prompt, response or key).
- Coach prompts forbid invented achievements/metrics and protected-trait inference; quoted evidence is checked against the resume and unverified quotes are flagged in the UI. Roadmap output has links removed and effort labelled as an estimate.
- *Still open:* live-key verification (`tests/manual/test_gemini_live.py`) and migration from the end-of-life `google-generativeai` SDK to `google-genai`.

## Recruiter data

- Resumes uploaded by a recruiter are the recruiter's own screening copies, stored privately with generated keys; they are never linked to candidate accounts, and candidates' private resumes are never visible to recruiters.
- Every job/candidate query filters on the recruiter's id; another recruiter's job or candidate returns 404 (tests: `test_recruiters_cannot_access_each_others_jobs`).
- Removing a candidate, deleting a job or deleting the account deletes the stored files.
- CSV export contains scores and skill lists only (no resume text), neutralises spreadsheet formulas (leading `= + - @`, tab, CR) and is recorded in the audit log.
- Analytics are per job, show the sample size and contain no names.

## Rate limiting

In-memory, per process: sign-in 10/min and registration 5/min per client address; upload 20/min, analysis 30/min, AI 10/min per session. With several worker processes each keeps its own counters (*later:* shared store if deployed with multiple workers).

## Responsible use

Scores are decision-support signals, not hiring decisions (shown in the app footer). Skill evidence says where a skill was mentioned, not proficiency. No protected characteristics are inferred or used.

## Known gaps

- `temp_resume.pdf` (a real person's resume) remains in the public Git **history**; removing it requires rewriting history and a force-push (owner decision).
- No email verification or password reset (password change while signed in is available and signs out other devices).
- No retention schedule or automatic deletion.
- Backups and restore drill not yet performed.
- `/ready` is public and shows dependency states (no secrets).
