# TalentSync AI

**Resume intelligence, candidate–job matching, recruiter screening, and practical career growth in one private workspace.**

TalentSync AI turns a resume and a target role into an explainable analysis: extracted skills, transparent ATS-style scoring, semantic matches, skill gaps, and next steps. Candidates can keep resume versions and analyses, request consent-gated Gemini feedback and learning roadmaps, and track progress across sessions. Recruiters can manage jobs, screen batches of resumes, compare candidates, review analytics, and export safe CSV reports.

> Scores are decision-support signals, not hiring decisions. TalentSync does not infer protected traits. AI feedback is advisory and never changes deterministic analysis scores.

---

## What the product does

### Candidate workspace

- Upload private PDF resumes; retain named resumes and version history.
- Parse text using PDF extraction with bounded optional OCR, then inspect extraction quality and warnings.
- Analyze a saved resume version against a supplied job description or the sample-job dataset.
- Review extracted skills, evidence, partial matches, missing skills, semantic similarity, ATS-style score breakdowns, and ranked job matches.
- Compare saved analyses across resume versions or target jobs.
- Set a target role and manage profile, privacy, consent, sessions, password, and account data.
- Request Gemini Resume Coach feedback and Career Roadmaps only after purpose-specific consent.
- Reopen saved feedback and roadmaps without another provider request. Track recommendation and learning checklist progress across sign-ins and devices.

### Recruiter workspace

- Create and manage jobs with recruiter-reviewed requirements.
- Parse a job description into editable suggestions before saving it.
- Upload batches of candidate resumes for a specific job; review parsed, failed, and duplicate files.
- Rank candidates with the same explainable scoring pipeline; rescore when role requirements change.
- Compare candidates, inspect per-skill coverage, review job analytics, and export formula-safe CSV.
- Recruiter resume copies remain isolated from candidate accounts; each recruiter's records are private to that recruiter.

### AI features

- Google Gemini is optional. Resume Coach and Roadmap use the supported `google-genai` SDK from a lazy backend-only client.
- The configured model defaults to `gemini-2.5-flash`. The API key stays on the server in `GEMINI_API_KEY`.
- The Coach sends minimized resume text only after consent. The Roadmap sends skills, gaps, role, and user-entered learning goals, never resume text.
- Structured JSON output is requested against the Pydantic response schema, validated before use, and retried once for transient provider failures or an invalid structured response.
- Saved AI generations are versioned records associated with the authenticated user and analysis. Regeneration creates another history item; a failure preserves prior saved content.
- The AI does not assign or modify ATS or semantic scores, fabricate achievements, or return provider prompts/raw responses to the browser.

---

## Architecture

```text
React + TypeScript + Vite
        │ cookie session, CSRF header, JSON envelopes
        ▼
FastAPI ── authentication / candidate APIs / recruiter APIs / consent-gated AI
        │
        ├── PostgreSQL via SQLAlchemy 2 and Alembic
        ├── Private generated-key resume storage
        ├── PDF parsing, OCR limits, NLP skill extraction
        ├── Sentence Transformers + FAISS semantic retrieval
        │        └── TF-IDF fallback when semantic retrieval is unavailable
        └── Google Gemini via google-genai (optional)
```

The React application in `frontend/` is the canonical product UI. `app/streamlit_app.py` is a legacy local demo, not the authenticated production workflow.

### Main technology

| Area | Implementation |
|---|---|
| Frontend | React 19, TypeScript, Vite, React Router, TanStack Query, Axios, Recharts, Framer Motion |
| API | Python, FastAPI, Pydantic, cookie-based sessions |
| Persistence | PostgreSQL, SQLAlchemy 2, Alembic; SQLite is for isolated tests |
| Resume processing | pdfplumber, PyMuPDF, pypdf, bounded EasyOCR, NLTK, controlled skill vocabulary |
| Retrieval | Sentence Transformers embeddings, FAISS index, TF-IDF fallback |
| Optional AI | `google-genai`, structured JSON, server-side Pydantic validation, explicit consent |
| Tests | pytest, Vitest, Testing Library; opt-in live Gemini tests use synthetic inputs |

---

## Repository map

```text
backend/
  auth.py, main.py, models.py       FastAPI app, authorization, request/response schemas
  core/                             settings, security, logging, errors and envelopes
  db/                               SQLAlchemy models, engine and sessions
  routers/                          auth, resumes, analyses, consents/AI, recruiter jobs
  services/                         parsing, analysis, retrieval, feedback, roadmap, Gemini client
preprocessing/                      text cleaning, skill extraction and normalization
pdf_parser/                         PDF extraction and OCR support
frontend/src/
  pages/app/                        candidate and recruiter workflows
  components/                       reusable UI, privacy, brand and interaction components
  services/                         typed API calls
  types/                            API contracts
migrations/versions/                ordered, additive Alembic schema changes
tests/                              SQLite-safe automated backend coverage
tests/manual/                       opt-in provider/PostgreSQL checks
docs/                               setup, API, database, security, testing and operations
datasets/                           sample resume/job data used by local evaluation
faiss_index/                        shipped sample-job retrieval index
```

---

## Run locally on Windows

Use PowerShell from the repository root. The explicit `.venv` interpreter in the Uvicorn command prevents the server from silently using a different Python than the one where dependencies were installed.

### 1. Prerequisites

- Python 3.11–3.13
- Node.js and npm compatible with the committed lockfile
- PostgreSQL 18 (or a supported PostgreSQL version) and a database/user prepared for TalentSync
- Git LFS only if the chosen checkout source requires it for the repository's large assets

Do not point tests at a database containing user data. Backend test configuration uses a temporary SQLite database by default.

### 2. Python environment

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If `.venv` already exists, reuse it and install the declared dependencies into that environment rather than replacing it.

### 3. Environment configuration

```powershell
Copy-Item .env.example .env
```

Edit the local `.env` with your own PostgreSQL connection values. Never commit or paste `.env` contents. The application expects:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL SQLAlchemy URL, e.g. `postgresql+psycopg://USER:PASSWORD@localhost:5432/DBNAME` |
| `GEMINI_API_KEY` | Optional Google AI Studio key; omit/leave blank to run deterministic features without Gemini |
| `GEMINI_MODEL` | Optional model override; default `gemini-2.5-flash` |
| `GEMINI_TIMEOUT_SECONDS` | Provider request timeout; default 30 seconds |
| `GEMINI_MAX_RETRIES` | Extra attempts for transient failures; default 1, no retry for quota errors |
| `AI_DAILY_LIMIT_PER_USER` | Per-user Coach/Roadmap daily usage limit; default 20 |
| `STORAGE_DIR` | Private resume storage directory; default `storage` |
| `CORS_ORIGINS` | JSON list of allowed browser origins; wildcard `*` is rejected |
| `APP_ENV` | `development` or `production`; production enforces HTTPS-safe settings |
| `SESSION_COOKIE_SECURE` | Set `true` when served over HTTPS; required in production |
| `RETRIEVAL_BACKEND` | `faiss` by default; use `tfidf` for keyword fallback |
| `FAISS_STARTUP_PROBE` | Child-process import probe for FAISS; defaults to `true` |
| `MAX_UPLOAD_MB`, `MAX_PDF_PAGES`, `MAX_OCR_PAGES` | Resume upload and parsing bounds |

The complete environment template documents further security, retention, rate-limit, and batch-screening settings.

### 4. Database schema

Inspect the current revision first:

```powershell
.\.venv\Scripts\python.exe -m alembic current
```

After confirming the target `DATABASE_URL` and taking an appropriate backup, apply committed migrations:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Current head is `0004` (`saved_ai_artifacts`). This additive migration stores validated AI result generations and their progress. It does not create a PostgreSQL database or reset existing data. See [docs/DATABASE.md](docs/DATABASE.md) and [docs/LOCAL_SETUP.md](docs/LOCAL_SETUP.md) before changing a database.

### 5. Start the backend

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000
```

- API documentation: http://localhost:8000/docs
- Liveness: http://localhost:8000/health
- Dependency readiness: http://localhost:8000/ready?check=true

`/health` reports process liveness only. `/ready` checks database connectivity/migration state, retrieval, text-cleaning mode, and whether the optional Gemini key is configured. A missing Gemini key does not disable deterministic resume analysis.

### 6. Start the frontend

In a second PowerShell window:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open http://localhost:5173. The API base defaults to `http://localhost:8000`; override it with `VITE_API_BASE_URL` only when the API is hosted elsewhere.

---

## Main application workflows

### Candidate

1. Register or sign in as a candidate.
2. Upload a PDF in Resume Library; review parsing quality and extracted text.
3. Run an analysis against a job description or sample match.
4. Inspect skill evidence, ATS breakdown, semantic match, and missing requirements.
5. To use Coach or Roadmap, review and grant the distinct consent for that feature.
6. Generate feedback or a roadmap explicitly. Each successful generation is saved separately.
7. Return to a saved generation or mark checklist items complete; progress survives refresh and sign-in.
8. Upload a new resume version and create a new analysis to calculate new scores. Completing AI checklist items never changes scores.

### Recruiter

1. Register or sign in as a recruiter and create a job.
2. Confirm title, description, location, work mode, and required/preferred skills.
3. Upload candidate resume copies to that job; inspect failures and duplicates.
4. Review ranking, stale-score indicators, candidate detail, and comparison.
5. Use analytics and CSV export for the job; recruiter records and candidate-owned resumes are isolated.

### Optional live Gemini check

The two unit-independent service checks and two actual API endpoint checks use synthetic resume content and a temporary test database. They consume provider quota. Never use a real applicant's data for this diagnostic.

```powershell
$env:RUN_GEMINI_LIVE = "1"
$env:GEMINI_API_KEY = "your-key"
.\.venv\Scripts\python.exe -m pytest tests/manual/test_gemini_live.py tests/manual/test_gemini_api_live.py -v -rs --basetemp=./.pytest_tmp
Remove-Item Env:RUN_GEMINI_LIVE, Env:GEMINI_API_KEY
```

Do not put the key on a command line that will be saved in shell history or share terminal output containing it.

---

## API surface

Every response uses a common success/error envelope. Authenticated writes require the `X-Requested-With: XMLHttpRequest` header. Browser sessions use HttpOnly cookies; credentials are never stored in browser local storage.

| Area | Principal routes |
|---|---|
| Operations | `GET /health`, `GET /ready`, `GET /` |
| Authentication | `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `POST /auth/logout_all`, `GET/PATCH /auth/me`, export and account deletion routes |
| Candidate resumes | `/resumes` and version routes; upload, list, read, download, rename and delete owned records |
| Analyses | `/analyses` create/list/read/delete and `/analyses/compare` |
| Consent | `GET /consents`, `PUT /consents/{purpose}`, `GET /consents/history` |
| AI generation | `POST /ai/resume_feedback`, `POST /ai/career_roadmap` |
| Saved AI results | `/ai/resume_feedback/history`, `/ai/resume_feedback/saved/...`, `/ai/career_roadmaps` and checklist/milestone routes |
| Recruiter jobs | `/jobs` create/list/parse/update/status, candidate screening, retry, rescore, comparison, analytics and CSV export |
| Legacy compatibility | Stateless `/upload_resume`, `/analyze_resume`, `/rank_candidates`, `/resume_feedback`, `/career_roadmap` |

See [docs/API.md](docs/API.md) for request/response details and stable error codes.

---

## Testing and quality checks

Run backend tests with the Windows-safe temporary directory:

```powershell
.\.venv\Scripts\python.exe -m pytest -q -rs --basetemp=./.pytest_tmp
```

The normal backend suite uses a temporary SQLite database and mocks Gemini. It does not verify PostgreSQL service availability or live provider access. PostgreSQL backup/restore checks require a dedicated `TEST_DATABASE_URL` and PostgreSQL tools; NLTK-dependent tests require the stopwords and WordNet corpora.

Run frontend checks from `frontend/`:

```powershell
npm run lint
npm test
npm run build
```

For repeatable local setup, end-to-end workflows, accessibility and manual scenarios, see [docs/TESTING.md](docs/TESTING.md) and [docs/WORKFLOW_TESTING_HANDBOOK.md](docs/WORKFLOW_TESTING_HANDBOOK.md).

---

## Privacy and security

- Resume PDFs and extracted text live in private storage/database records and are not publicly served.
- Every resume, analysis, recruiter, roadmap, feedback, and progress operation is scoped to the authenticated owner.
- Gemini receives only purpose-specific, minimized inputs after explicit consent. Roadmap requests never include resume text.
- AI outputs are treated as untrusted structured data, validated with Pydantic, and rendered as text rather than HTML.
- Logs contain request metadata, not credentials, resume text, prompts, or full AI responses.
- Account or source analysis deletion cascades to associated saved AI generations and checklist progress.
- Production requires HTTPS, secure cookies, explicit HTTPS CORS origins, and a real PostgreSQL password. Do not expose the legacy Streamlit demo publicly.

Review [docs/SECURITY_PRIVACY.md](docs/SECURITY_PRIVACY.md), [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md), and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) before deployment.

---

## Documentation

- [Windows local setup](docs/LOCAL_SETUP.md)
- [API reference](docs/API.md)
- [Database and migrations](docs/DATABASE.md)
- [Testing guide](docs/TESTING.md)
- [Complete workflow testing handbook](docs/WORKFLOW_TESTING_HANDBOOK.md)
- [Operations, backups and retention](docs/OPERATIONS.md)
- [Security and privacy](docs/SECURITY_PRIVACY.md)
- [Deployment guidance](docs/DEPLOYMENT.md)
- [Engineering log](docs/ENGINEERING_LOG.md)

## Current limitations

- Production deployment requires owner-managed PostgreSQL, HTTPS, reverse proxy, backup, and secrets configuration.
- OCR and PDF reading quality depends on source document quality; complex multi-column layouts can affect extraction order.
- FAISS/embedding availability is machine-dependent; the TF-IDF retrieval fallback remains available.
- Gemini is optional and subject to provider availability, quota, model compatibility, and consent.
- Email verification and password reset are not implemented; a signed-in user can change their password.
- Automated accessibility checks do not replace a human screen-reader review.

---

## Contributing safely

1. Create a focused branch and preserve existing local work.
2. Make schema changes with additive Alembic migrations; do not use `create_all()` against application databases.
3. Add tests for ownership, data retention, error paths, and both SQLite and PostgreSQL behavior where relevant.
4. Keep secrets in local environment configuration and synthetic data in tests.
5. Run backend tests, frontend lint/tests/build, and inspect `git diff --check` before proposing a change.
