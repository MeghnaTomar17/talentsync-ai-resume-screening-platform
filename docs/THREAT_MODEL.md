# Threat Model and Security Checklist

Phase 7 (spec §18), 2026-11-29. Scope: the React app, the FastAPI backend, PostgreSQL, private file storage and the optional Gemini calls, as deployed by `docs/DEPLOYMENT.md`. The legacy Streamlit app (`app/streamlit_app.py`) is a local demo with no accounts and is **out of scope**: it must not be exposed on a network.

## 1. Assets

| Asset | Where | Why it matters |
|---|---|---|
| Resume files and extracted text | `STORAGE_DIR/resumes`, `resume_versions.extracted_text`, `screening_candidates` | Personal data (name, contact, history) |
| Analyses, scores, consent records | PostgreSQL | Personal data; consent is a legal record |
| Passwords | `users.password_hash` (Argon2id) | Account takeover |
| Session tokens | Browser cookie; SHA-256 in `user_sessions` | Account takeover |
| Gemini API key | Backend `.env` only | Cost, quota abuse |
| Backups | `backups/` (wherever the operator keeps them) | Full copy of all the above |

## 2. Actors

- **Anonymous internet user** — can reach the public routes only.
- **Signed-in candidate / recruiter** — may try to read or change other users' objects (IDOR), or use the other role's features.
- **Malicious file author** — a crafted PDF uploaded by a candidate or included in a recruiter batch.
- **Malicious website** — tries to use a signed-in user's cookie (CSRF) or frame the app.
- **Operator with server access** — trusted, but logs and backups should not expose more than necessary.
- **Third-party AI provider (Google)** — receives only what the user consented to.

## 3. Flows, threats and mitigations

| Flow | Threat (STRIDE) | Mitigation | Evidence |
|---|---|---|---|
| Register / sign in | Password guessing (S) | Argon2id; 10–128 chars, not repetitive, not the email name; 10 attempts/min per address **and** 20 per 15 min per account; same error for unknown email and wrong password; dummy hash for timing | `test_auth.py`, `test_hardening.py::test_sign_in_is_limited_per_account_across_addresses` |
| | Account enumeration (I) | Same login message; per-account limit also applies to unknown emails. Registration still returns 409 for a taken email (needs email verification to avoid; rate-limited) | `test_auth.py` |
| Session | Token theft / fixation (S) | 256-bit random token, HttpOnly, SameSite=Lax, `Secure` in production (enforced by `APP_ENV=production`), only its hash stored, new token per sign-in, expiry 12 h, revoke one / all, password change revokes other sessions | `test_auth.py`, `test_candidate_product.py` |
| Any state change | CSRF (T) | `X-Requested-With` required on POST/PUT/PATCH/DELETE + CORS allow-list (no `*`) + SameSite=Lax | `test_auth.py`, `test_hardening.py::test_security_headers_also_on_early_rejections` |
| Any resource route | IDOR / wrong role (E, I) | Every query filters on the signed-in user's id; other users' objects → 404; role dependencies on every route | `test_persistence.py::test_users_cannot_access_each_others_data`, `test_recruiter.py::test_recruiters_cannot_access_each_others_jobs`, `test_hardening.py` sweep over **all** routes (401 when signed out, 403 for the wrong role) |
| Upload | Malicious / huge PDF (D, T) | Body-size limit before parsing; per-file 5 MB, 10 pages; PDF signature, encryption and structure checks; OCR max 5 pages, pages rendered ≤ 2000 px, OCR time budget; working copy deleted in `finally`; parsers' exceptions become a failed parse | `test_pipeline_reliability.py`, `test_hardening.py` |
| | Path traversal via filename (T) | Client filename never used in a path; generated keys validated by regex and resolved-path check (also when restoring a backup archive) | `test_persistence.py::test_storage_rejects_path_traversal_keys` |
| File download | Content sniffing / XSS (T) | `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, CSP `default-src 'none'` on all API responses | `test_hardening.py::test_security_headers_on_api_responses` |
| JSON endpoints | Memory exhaustion (D) | `MAX_JSON_BODY_BYTES` (1 MB) checked from `Content-Length`; max lengths on all text fields; per-user rate limits | `test_hardening.py` |
| CSV export | Formula injection (T) | Cells starting with `= + - @`, tab or CR are prefixed | `test_recruiter.py` |
| Gemini | Data sent without consent (I) | Purpose-specific consent checked on the server before any data is read; contact details removed; roadmap never sends resume text; daily limit | `test_ai_features.py`, `test_persistence.py::test_ai_features_never_call_gemini_without_consent` |
| | Prompt injection in a resume changes scores (T) | AI output never changes scores or ranking; output validated against a schema; quoted evidence checked against the resume | `test_ai_features.py` |
| Logs | Personal data leak (I) | Logs hold method, path, status, time, request id, counts; never resume text, filenames, passwords, tokens, prompts; validation errors without input values | `test_persistence.py::test_logs_contain_no_resume_content_or_filenames`, `test_pipeline_reliability.py` |
| Errors | Internal detail leak (I) | Stable `error_code`, generic 500 message; traceback only in the server log | `test_pipeline_reliability.py` |
| Framing | Clickjacking (T) | `X-Frame-Options: DENY`, CSP `frame-ancestors 'none'` (API); the static frontend host must send the same (DEPLOYMENT.md) | `test_hardening.py` |
| Configuration | Insecure production settings (E) | `APP_ENV=production` refuses to start with non-Secure cookies, non-https origins, `*`, SQLite or a placeholder DB password; `/docs` hidden | `test_hardening.py::test_production_app_refuses_unsafe_settings_and_hides_docs` |
| Retention | Data kept forever (I) | Users delete resumes, analyses, jobs, candidates or the whole account (files removed); `maintenance purge` deletes ended sessions (30 days) and audit events (365 days); `check-storage --delete-orphans` removes unreferenced files | `test_persistence.py`, `test_hardening.py` |
| Backups | Loss of data (D) / backup leak (I) | `maintenance backup` + verified `restore` (checksums, row counts, revision); backups contain personal data and must be stored like the database | `test_hardening.py::test_backup_and_restore_round_trip`, drill in ENGINEERING_LOG |
| Dependencies | Known vulnerable packages (T) | pip-audit and npm audit clean on 2026-11-29 | ENGINEERING_LOG |

## 4. Security checklist (Phase 7 exit gate)

| # | Item | Status |
|---|---|---|
| 1 | Threat model of core flows | Done (this file) |
| 2 | Authentication and session review | Done — per-account sign-in limit added |
| 3 | Authorization at every resource endpoint | Done — automated sweep of all routes (sign-in + role); object ownership tests per resource |
| 4 | Upload and parser hardening | Done — body limits, render-size cap, OCR time budget. Limitation: a single text-parser call cannot be interrupted (no per-parse process isolation) |
| 5 | CORS and rate limiting | Done — explicit origins, CORS outermost so errors are readable; limits per address, per session and per account. Limitation: counters are per process (run one worker or put a shared limiter in front) |
| 6 | Privacy and retention review | Done — retention purge and orphan cleanup added; schedule in OPERATIONS.md |
| 7 | Dependency/security scan | Done — 0 known vulnerabilities (pip-audit, npm audit) after upgrades |
| 8 | Logging and monitoring | Done — request ids, rotating log file, `/health` and `/ready`; no resume content in logs |
| 9 | Database backup/restore drill | Done — PostgreSQL 16, see ENGINEERING_LOG 2026-11-29 |
| 10 | Keyboard / screen-reader review | Done (automated): axe-core WCAG 2.1 AA on every page, light + dark, 390 px; skip link and focus checks. **Not done:** a session with a real screen reader (NVDA/VoiceOver) |
| 11 | Performance and load checks | Done (small scale) — see ENGINEERING_LOG; no large-scale load test |
| 12 | Deployment configuration | Done — DEPLOYMENT.md; production settings enforced at start-up |

## 5. Open risks (owner decisions or later work)

| Risk | Severity | Mitigation now | Needed to close |
|---|---|---|---|
| `temp_resume.pdf` (a real person's resume) is still in old Git history | High (privacy) | Untracked since `ea6d840`; Streamlit still writes it locally (ignored by Git) | Owner decision: rewrite history (`git filter-repo`) and force-push, and ask collaborators to re-clone |
| No email verification / password reset | Medium | Password change while signed in; registration rate limit | An email service |
| In-memory rate limits are per process | Medium | Single worker documented | Shared store (e.g. Redis) if scaled out |
| `google-generativeai` SDK is end-of-life | Medium | Isolated in `gemini_client.py`; no known CVE | Move to `google-genai` and verify with a real key |
| Real Gemini integration never run here | Medium | Mocked tests; opt-in live test exists | Owner runs `tests/manual/test_gemini_live.py` with a key |
| Text-parser calls cannot be time-limited | Low | Size/page limits bound the input | Process isolation for parsing if abuse is seen |
| `/ready` is public | Low | Shows dependency states only, no secrets | Restrict at the proxy if preferred |
