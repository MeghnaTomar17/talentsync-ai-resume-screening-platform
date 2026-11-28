# Changelog

## Unreleased — spec Phase 7 (2026-11-29)

### Added
- `APP_ENV=production`: the API refuses to start with insecure settings and hides `/docs`.
- Security headers on every response; `X-Request-ID` header matching the log line.
- Request size limits (413 `request_too_large`) and maximum lengths for resume/job text.
- Per-account sign-in limit (20 attempts per 15 minutes).
- `python -m backend.maintenance purge | check-storage | backup | restore`.
- OCR page render-size cap and time budget (`OCR_TIME_BUDGET_SECONDS`).
- `frontend/e2e/a11y.cjs` (axe-core + keyboard audit), `scripts/load_check.py`.
- Docs: `THREAT_MODEL.md`, `DEPLOYMENT.md`, `OPERATIONS.md`.

### Changed
- Dependencies with known vulnerabilities upgraded (Python and npm audits clean); legacy Streamlit 1.66.1.
- Colours, headings, skip links, progress bars, chart focus and page titles fixed for WCAG 2.1 AA.
- Workspace pages load on demand (first download 917 kB → 436 kB).

### Removed
- `torchaudio` from `requirements.txt` (unused).

## Unreleased — spec Phases 4–6 (2026-11-13)

### Added
- Candidate: profile (name, target role), password change, JSON data export, resume rename, per-version analysis/download/text, analysis comparison, Job Matches and Skill Gaps pages, score trend.
- Recruiter: jobs (draft/open/paused/closed) with separate required and preferred skills, rules-based requirement suggestions, batch upload (20 PDFs) with per-file status, duplicates and retry, explainable ranking with filters, re-score after requirement changes, candidate detail, side-by-side comparison, job analytics, CSV export, screening history.
- Optional AI: structured, validated Coach feedback with evidence checks; structured roadmap with experience level and learning goals; consent notice listing what is sent; consent history; daily AI limit.
- Frontend unit tests (Vitest) and a full candidate + recruiter browser journey script.
- Migrations `0002` (users.target_role) and `0003` (jobs, screening batches, screening candidates).

### Changed
- Job recommendations explain matched and missing skills.
- Coach removes email addresses, phone numbers and links before sending; roadmap output has links removed.
- `CONSENT_POLICY_VERSION` is now `2026-11-13`: users must agree again to the updated notice.
- Gemini errors use stable codes (`ai_not_configured`, `ai_rate_limited`, `ai_timeout`, `ai_unavailable`, `ai_output_invalid`, `ai_daily_limit`).

### Removed
- The unsaved one-off ranking page (`/app/ranking` now opens Jobs). `POST /rank_candidates` is unchanged.

## Unreleased — spec Phases 1–3 (2026-11-12)

### Added
- Accounts for candidates and recruiters: registration, sign-in, sign-out, sign-out everywhere, account deletion.
- Saved resumes with versions, private file storage, extracted-text review and PDF download.
- Saved, immutable analyses with history; each records the resume version and scoring/extractor/vocabulary versions.
- Consent screen for each optional Gemini feature (Coach, Roadmap); consent can be withdrawn in Account & Privacy.
- Evidence for every extracted skill (where it was found and a snippet).
- Upload checks with clear messages: not a PDF, too large, too many pages, password-protected, damaged, no text / scanned.
- Extraction warnings and recommendations (scanned pages, OCR used, multi-column layout, very little text).
- `/ready` endpoint describing database, retrieval and AI configuration.

### Changed
- Fewer wrong skills from ordinary words and company names (e.g. Oracle, Shell, Spark, Excel, transformers, "5 ml"); "Spring" is no longer reported as Spring Boot; "Go" is found in sentences such as "services in Go".
- Job recommendations are labelled as sample data; the analysis says when keyword matching replaced semantic matching.
- Ranking ties are ordered deterministically.
- Coach and Roadmap no longer call Gemini when the page opens; they run only on request, after consent.
- `/health` is now a liveness check only.

### Removed
- Browser `sessionStorage` as the store for resume text and analysis results.
- `temp_resume.pdf` from version control (it is still in older commits).

### Security
- Session cookie (HttpOnly, SameSite=Lax), Argon2id password hashes, CSRF header requirement, explicit CORS origins, per-user/IP rate limits, server-side role and ownership checks, no resume text or file names in logs or error responses.
