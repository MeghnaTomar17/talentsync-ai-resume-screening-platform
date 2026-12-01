# TalentSync AI — Final Report (spec §21)

> **Historical snapshot (2026-11-29).** This report describes branch `phases-7-8` at verified commit `7a69314`; it is not a statement of current branch state or current verification. See the dated entries in [ENGINEERING_LOG.md](ENGINEERING_LOG.md) and current setup/configuration docs for present guidance.

Evidence for the claims below is in [ENGINEERING_LOG.md](ENGINEERING_LOG.md) (one entry per phase, with commands and counts).

## 1. Product status

**Release candidate for local use.** Spec phases 0–8 are implemented and their automated checks pass. It is not "production-ready": no server deployment, Windows run, live Gemini call or screen-reader session has been performed.

| Complete | Partial | Not implemented |
|---|---|---|
| Candidate and recruiter accounts and workflows; PDF upload/validation/parsing with OCR fallback; evidence-backed skill extraction; explainable ATS score; job matching with source labels; skill gaps; history and versions; recruiter jobs, batch screening, ranking, comparison, analytics, CSV export; consent-gated Gemini Coach and Roadmap; deletion and data export; security hardening; backup/restore; accessibility fixes | Gemini (mocked tests only); job dataset and skill vocabulary are technology-focused; skill labels unreviewed; Windows setup written but not executed | Password reset and email verification (no email service); notifications and application tracking (spec Phase 9, optional) |

## 2. Architecture

React 19 + TypeScript + Vite (`frontend/`, TanStack Query, React Router, Recharts; workspace pages lazy-loaded) → cookie session → FastAPI (`backend/`: routers for auth, resumes, analyses, consents/AI, jobs; one analysis service shared by candidate analysis and recruiter ranking) → PostgreSQL 16 via SQLAlchemy 2 + Alembic (migrations `0001`–`0003`) and private file storage (`STORAGE_DIR/resumes`, generated keys). ML/NLP: PyMuPDF/pdfplumber/pypdf + EasyOCR, rules/alias skill extraction with a controlled vocabulary, Sentence-Transformers `all-MiniLM-L6-v2`, FAISS index of 2,277 sample jobs with a TF-IDF fallback and a crash-safe probe. Gemini only for Coach/Roadmap, behind consent. Streamlit (`app/streamlit_app.py`) is a legacy local demo.

## 3. Feature matrix (spec §20)

| Requirement | Status | Evidence |
|---|---|---|
| Candidate account and workflow | Met | `journey.cjs` (candidate part), `test_candidate_product.py` |
| Recruiter account and workflow | Met | `journey.cjs` (recruiter part), `test_recruiter.py` |
| Resume upload and parsing | Met | `test_pipeline_reliability.py`, `test_pdf_parser.py` |
| Extraction evaluated on labelled held-out data | Met, with caveat | held-out micro P 98.7 / R 100 / F1 99.3 on 17 resumes; labels not human-reviewed |
| Skills normalized and evidence-backed | Met | `test_skill_extraction.py` |
| ATS scores explainable and reproducible | Met | `test_ats_scoring.py`, `test_recruiter.py` (ranking = single-analysis formula) |
| Job matching labels data sources | Met | `source: sample_dataset`, `retrieval_method` in every response |
| Ranking / comparison | Met | `test_recruiter.py`, `journey.cjs` |
| History persists | Met | `test_persistence.py` |
| Gemini consent-gated (server-side) | Met | `test_ai_features.py`, provider never called without consent |
| Deletion and privacy controls | Met | `test_persistence.py`, account deletion test |
| Professional, coherent appearance | Met (owner to judge) | screenshots from `journey.cjs` |
| Responsive | Met | 390 px overflow checks on 9 pages; axe at 390 px |
| No inert controls / fake data | Met | controls reviewed in Phases 4–5 (ENGINEERING_LOG); journeys exercise the main controls; sample jobs labelled as sample data |
| Loading/empty/error states | Met | Vitest suites |
| Accessible forms/navigation/focus | Met (automated) | `a11y.cjs`: 0 axe violations, skip link, focus indicators; no screen-reader session |
| Distinct candidate/recruiter navigation | Met | `auth.test.tsx` |
| FastAPI starts reliably; migrations; persistence | Met | clean-clone run |
| Object-level authorization | Met | route-wide sweep in `test_hardening.py` + per-resource tests |
| Upload validation, private storage | Met | tests above |
| FAISS/retrieval/fallback verified | Met on Linux | `/ready`, crash-probe tests; Windows not verified |
| Consistent errors; truthful health/readiness | Met | `test_pipeline_reliability.py`; `/ready` now also reports text-cleaning mismatch |
| No committed secrets | Met | scan in Phase 8 |
| No resume content in logs | Met | `test_logs_contain_no_resume_content_or_filenames` |
| CORS and rate limits | Met | `test_auth.py`, `test_hardening.py` |
| Retention/deletion documented and tested | Met | OPERATIONS.md, `test_hardening.py` |
| Backup/restore tested | Met | drill + automated round trip on PostgreSQL |
| Backend tests / frontend tests / build / E2E pass | Met | §8 |
| Clean clone setup verified | Met on Linux | Phase 8 entry |
| README and setup accurate; owner handoff complete | Met at the time of this snapshot | README and LOCAL_SETUP.md |
| Final commit hash and branch supplied | Met | top of this file |

## 4. Database

Tables: `users`, `user_sessions`, `resumes`, `resume_versions`, `analyses`, `extracted_skills`, `consent_records`, `audit_events`, `jobs`, `screening_batches`, `screening_candidates` (docs/DATABASE.md). All schema changes are Alembic migrations, tested up/down on PostgreSQL and SQLite; a test fails if models and migrations drift. Ownership columns cascade on account deletion. Backups: `python -m backend.maintenance backup|restore` (pg_dump custom format + stored PDFs + manifest with checksums and row counts). Deletion: per object or whole account, files removed; retention purge for sessions (30 days) and audit events (365 days).

## 5. Security and privacy

Argon2id passwords; random session token in an HttpOnly SameSite=Lax cookie (Secure in production), hash stored; CSRF header; explicit CORS; rate limits per address, session and account; server-side roles and owner filters (404 for others' objects) checked on every route; PDF signature/size/page/encryption checks, OCR caps, body-size limits, generated storage keys; security headers; production start-up refuses unsafe settings. Gemini: purpose-specific consent recorded and enforced on the server, contact details removed, roadmap without resume text, withdrawal honoured, output validated and never used for scores. Logs without personal content; request ids. Threat model and open risks: docs/THREAT_MODEL.md.

## 6. ML evaluation

Labelled set of 37 resumes (20 synthetic, 17 from the dataset) split dev 11 / validation 9 / test 17; rules were developed on dev and checked on validation only. Held-out test: micro precision 98.7 %, recall 100 %, F1 99.3 %; macro F1 94.1 %; one known false positive (American Welding Society → AWS). Labels are drafts (0 human-reviewed), so these are indicative. The 2,484-PDF corpus is not labelled. Scoring: `ATS = 0.4 × semantic + 0.3 × skill overlap + 0.3 × resume quality` (`ats-1.0`), components clamped and shown; ranking deterministic. Retrieval quality has no labelled relevance set (not evaluated beyond functional tests); the shipped index is verified to match the preprocessing when the NLTK corpora are installed.

## 7. Frontend

Pages: landing, sign-in, register, forgot-password notice; candidate overview, upload, resumes, analysis, history, compare, job matches, skill gaps, coach, roadmap, account; recruiter overview, jobs, new/edit job, job detail (ranking, uploads, analytics), candidate detail, comparison, screening history, account. Checks: 45-step browser journey on the production build; axe-core WCAG 2.1 AA with 0 violations on 28 page views (light, dark, 390 px); skip link, single `<h1>`, visible focus; no horizontal overflow at 390 px on 9 pages; 34 Vitest tests.

## 8. Testing (clean clone, commit `7a69314`)

| Command | Pass | Fail | Skip |
|---|---|---|---|
| `python -m pytest tests -q` (SQLite, NLTK corpora) | 263 | 0 | 3 |
| same on PostgreSQL 16.15 | 264 | 0 | 2 (opt-in live Gemini) |
| `npm test` | 34 | 0 | 0 |
| `npm run lint`, `npm run build` | OK | – | – |
| `node e2e/journey.cjs` | 45 | 0 | – |
| `node e2e/a11y.cjs` | 68 | 0 | – |
| `pip-audit -r requirements.txt`, `npm audit` | 0 known vulnerabilities | | |

## 9. Environment (verified)

Ubuntu 24.04 container, Python 3.12.3, PostgreSQL 16.15, Node 22.23.5 / npm 10.9.9, Chromium (Playwright). Key packages: FastAPI 0.142.2, Starlette 1.3.1, SQLAlchemy 2.0.55, Alembic 1.20.1, torch 2.13.0 (CPU), sentence-transformers 5.6.0, faiss-cpu 1.15.1, React 19, Vite 8.4.

## 10. Local setup

Windows PowerShell guide: [LOCAL_SETUP.md](LOCAL_SETUP.md). Written for Windows, executed on Linux at the time of this snapshot.

## 11. Git

Branch `phases-7-8` (13 commits on top of `main` @ `c9df5d8`), working tree clean at the time of this snapshot. This historical branch and status are not current. The local owner handoff document is not part of the public documentation set.

## 12. Known limitations

Windows, FAISS-on-Windows, live Gemini, production deployment, screen-reader use and large-scale load are not verified. `temp_resume.pdf` remains in Git history. Dataset licence for `datasets/Resume` to be confirmed. No password reset/email verification. In-memory rate limits (one worker). `google-generativeai` SDK end-of-life. Technology-focused vocabulary and sample jobs. Unreviewed skill labels. Two-column PDFs can be read out of order (warned). Batch screening is synchronous (≤ 20 files per request). Single text-parser calls are not time-limited.

## 13. Production deployment

Configured in code: `APP_ENV=production` checks, Secure cookies/HSTS, https-only CORS, hidden API docs, security headers, body limits, `--proxy-headers` guidance, one worker, backup/retention commands. Environment-specific (docs/DEPLOYMENT.md): domains and TLS, reverse proxy (body limit 110 MB, 300 s timeout, static-site CSP), service manager, PostgreSQL hosting, off-site encrypted backups, log shipping/alerting.

## 14. Owner action required

1. Push the branch: `git push -u origin phases-7-8`, review, merge into `main`.
2. Supply the PostgreSQL password (`DATABASE_URL`) and, optionally, `GEMINI_API_KEY`; run the live Gemini test once.
3. Run the setup on Windows following [LOCAL_SETUP.md](LOCAL_SETUP.md) and report any step that differs.
4. Decide on rewriting history to remove `temp_resume.pdf`, and confirm the licence of `datasets/Resume`.
5. For a server: domain, TLS, proxy and backup storage (docs/DEPLOYMENT.md).
# Historical report note

This report captures an earlier verification snapshot. Its `google-generativeai` end-of-life limitation was addressed on 2026-11-29; runtime paths now use `google-genai`. See `ENGINEERING_LOG.md` for current migration verification.
