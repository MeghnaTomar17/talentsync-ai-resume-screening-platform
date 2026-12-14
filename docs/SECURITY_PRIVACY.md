# Security and Privacy

Implementation controls in this guide are based on the current source tree. The owner reports a deployed environment and synthetic manual acceptance on 2026-12-14; see [deployment evidence and limitations](DEPLOYMENT.md#deployed-environment-owner-reported). This is not a penetration test, compliance review, or independent cloud configuration audit. Threats and open risks: `docs/THREAT_MODEL.md`; operations and recovery: `docs/OPERATIONS.md`.

## Authentication

- Email + password accounts; passwords hashed with **Argon2id** (`argon2-cffi`), never stored or logged in plain text. Hashes are upgraded on sign-in if the library parameters change.
- Password policy: 10–128 characters, not highly repetitive, must not contain the email name.
- Sign-in failure returns the same message for an unknown email and a wrong password; a dummy hash check keeps timing similar.
- Sign-in attempts are limited per client address (10/min) **and** per account (20 per 15 minutes, from any address; unknown emails are limited the same way).
- Registration with an existing email returns 409 (this reveals that the email is registered; unavoidable without email verification; mitigated by rate limiting).
- Sessions: a random 256-bit token in an **HttpOnly, SameSite=Lax** cookie (`ts_session`); `Secure` when `SESSION_COOKIE_SECURE=true` (required in production over HTTPS). Only the SHA-256 of the token is stored. Sessions expire after `SESSION_TTL_HOURS` (default 12) and are revoked on sign-out; "Sign out everywhere" revokes all of a user's sessions. Tokens are never placed in `localStorage`.
- Password reset: **not implemented** (no email service). The page says so.

### Optional Google OIDC

- Disabled unless `GOOGLE_OAUTH_ENABLED=true` and all client/callback/state-signing configuration is present; without credentials the existing password flow remains available.
- Uses Authlib's server-side authorization-code flow with transaction state, OIDC nonce, and S256 PKCE. The callback uses the configured exact redirect URI, code exchange occurs on the API, and the ID token is checked for signature, issuer, audience, expiry (zero leeway), and nonce. The handler also requires a non-empty stable `sub`, a normalized email, and `email_verified is true`.
- Requests only `openid email profile`. Provider access and refresh tokens are not persisted or returned to the browser. A short-lived signed HttpOnly cookie holds OAuth transaction state; a separate one-time HttpOnly onboarding cookie contains a random token whose hash is stored in the database for five minutes.
- New Google accounts are created only after role selection. A matching email never silently links an identity. Linking requires an active TalentSync session and current-password verification; the callback must return to the same unrevoked session, and a Google email owned by another account is rejected.
- Provider identity is keyed by Google's stable subject, not email. Database constraints prevent a subject from being mapped to two users or multiple Google identities from mapping to one user.
- Passwordless accounts use a null password hash, never a fabricated password. Account deletion requires a Google-authenticated session created within five minutes. Migration downgrade refuses while passwordless accounts remain.
- OAuth redirect destinations are fixed to `GOOGLE_FRONTEND_URL`; production settings restrict that URL and callback to the TalentSync production origins and require the frontend origin in `CORS_ORIGINS`.

## Authorization

- Enforced on the server (FastAPI dependencies in `backend/auth.py`); the React route guards are only for navigation.
- Roles: candidate (resumes, analyses, consent, AI features), recruiter (candidate screening). Unauthenticated users can reach only `/`, `/health`, `/ready`, `/auth/register`, `/auth/login` and `/auth/logout`. `tests/test_hardening.py` checks this for **every** route in the OpenAPI schema, and that each recruiter route rejects candidates and each candidate route rejects recruiters.
- Object level: queries always filter by the signed-in user's id; other users' objects return 404. Covered by `tests/test_persistence.py::test_users_cannot_access_each_others_data`.

## CSRF and CORS

- State-changing requests (POST/PUT/PATCH/DELETE) must include `X-Requested-With`; browsers cannot add it cross-site without a CORS preflight.
- CORS allows only the origins in `CORS_ORIGINS` (default `http://localhost:5173`, `http://127.0.0.1:5173`); the API refuses to start with `*`. CORS is the outermost middleware, so the browser can read early rejections (403/413).

## Response headers and request limits

- Every response: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cross-Origin-Resource-Policy: same-site`, `Permissions-Policy`, `Cache-Control: no-store` and `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` (except the `/docs` page); `Strict-Transport-Security` when cookies are Secure.
- Bodies larger than `MAX_JSON_BODY_BYTES` (JSON, 1 MB) or one full batch (multipart) are rejected with 413 before they are read; text fields have maximum lengths (resume text 100,000 characters, job descriptions 20,000).

## Production configuration

`APP_ENV=production` makes the API refuse to start unless `SESSION_COOKIE_SECURE=true`, every CORS origin is `https://`, and `DATABASE_URL` is PostgreSQL without a placeholder/default password; `/docs`, `/redoc` and `/openapi.json` are not served. If Google OAuth is enabled, client ID/secret, exact HTTPS callback, production frontend origin, and a random state-cookie signing secret of at least 32 characters are also required.

## Uploads and files

- PDF signature checked (not the extension or MIME type), size limit (`MAX_UPLOAD_MB`, default 5), page limit (`MAX_PDF_PAGES`, 10), encrypted and corrupted PDFs rejected, OCR limited to `MAX_OCR_PAGES` (5).
- Stored PDFs live under `STORAGE_DIR/resumes` with generated names; client filenames are display-only and never part of a path; storage keys are validated (no path traversal). Files are never served publicly; the owner can download their own file as an attachment.
- Working copies used during parsing are deleted in `finally`.
- OCR renders each page at most 2000 px on its longest side (a PDF can declare enormous pages) and starts no new page after `OCR_TIME_BUDGET_SECONDS` (60). A single text-parser call is not time-limited (no process isolation); the size and page limits bound its input.

## Logging

- Logs contain request id, method/path/status/time, counts and ids — not resume text, client filenames, passwords or tokens. The `X-Request-ID` response header matches the log line. Validation errors are logged and returned **without** the submitted values. Verified by `test_logs_contain_no_resume_content_or_filenames` and `test_validation_errors_do_not_echo_resume_text`.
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
- The backend uses the supported `google-genai` SDK through a lazy, backend-only client. The owner separately reported all four opt-in live Gemini tests passing on 2026-12-12 with synthetic content; live-provider calls are not part of normal CI.

## Recruiter data

- Resumes uploaded by a recruiter are the recruiter's own screening copies, stored privately with generated keys; they are never linked to candidate accounts, and candidates' private resumes are never visible to recruiters.
- Every job/candidate query filters on the recruiter's id; another recruiter's job or candidate returns 404 (tests: `test_recruiters_cannot_access_each_others_jobs`).
- Removing a candidate, deleting a job or deleting the account deletes the stored files.
- CSV export contains scores and skill lists only (no resume text), neutralises spreadsheet formulas (leading `= + - @`, tab, CR) and is recorded in the audit log.
- Analytics are per job, show the sample size and contain no names.

## Rate limiting

In-memory, per process: sign-in 10/min and registration 5/min per client address, sign-in 20 per 15 min per account; upload 20/min, analysis 30/min, AI 10/min per session. Stale keys are pruned so memory stays bounded. With several worker processes each keeps its own counters, so production runs one worker (DEPLOYMENT.md).

## Responsible use

Scores are decision-support signals, not hiring decisions (shown in the app footer). Skill evidence says where a skill was mentioned, not proficiency. No protected characteristics are inferred or used.

## Retention and backups

- Users delete their own data in the app (resumes, analyses, jobs, candidates, whole account; stored files are removed).
- `python -m backend.maintenance purge` deletes ended sessions after 30 days and audit events after 365 days; `check-storage --delete-orphans` removes files no record points to.
- `python -m backend.maintenance backup` / `restore` (PostgreSQL), drill recorded on 2026-11-29. Backups contain personal data (OPERATIONS.md).

## Dependencies

**Historical scan only:** `pip-audit -r requirements.txt` and `npm audit` reported no known vulnerabilities on 2026-11-29 after the upgrades recorded in [ENGINEERING_LOG.md](ENGINEERING_LOG.md). This is not a current dependency audit; rerun the commands against the present lockfiles before making a current security claim.

## Known gaps

- `temp_resume.pdf` (a real person's resume) remains in the public Git **history**; removing it requires rewriting history and a force-push (owner decision).
- No email verification or password reset (password change while signed in is available and signs out other devices).
- Rate limits are per process (one worker in production).
- Ongoing live Gemini availability is not guaranteed by the one successful opt-in synthetic-data run; repeat it when validating provider access or changing the integration.
- Accessibility was checked with axe-core and keyboard tests, not with a screen reader by a person.
- `/ready` is public and shows dependency states (no secrets).
