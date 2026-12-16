<p align="center">
  <img src="frontend/public/brand/talentsync-orbital-mark.png" alt="TalentSync AI orbital mark" width="112" />
</p>

<p align="center">
  <img src="docs/assets/talentsync-readme-banner.svg" alt="TalentSync AI — Potential, decoded. Resume intelligence, job matching, and career growth in one workspace." width="100%" />
</p>

<p align="center">
  <strong>Potential, decoded.</strong><br />
  An explainable resume analysis, job-matching, recruiter-screening, and career-development workspace.
</p>

<p align="center">
  <a href="#why-talentsync">Overview</a> ·
  <a href="#capabilities">Capabilities</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#get-started">Get started</a> ·
  <a href="#quality-checks">Testing</a> ·
  <a href="docs/README.md">Documentation</a>
</p>

<p align="center">
  <a href="https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/workflows/ci.yml"><img alt="CI status on main" src="https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/workflows/ci.yml/badge.svg?branch=main" /></a>
  <a href="https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/workflows/browser-e2e.yml"><img alt="Browser E2E and accessibility status on main" src="https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/workflows/browser-e2e.yml/badge.svg?branch=main" /></a>
  <img alt="Python 3.11–3.13" src="https://img.shields.io/badge/Python-3.11%E2%80%933.13-3776AB?logo=python&logoColor=white" />
  <img alt="FastAPI" src="https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white" />
  <img alt="React and TypeScript" src="https://img.shields.io/badge/UI-React%2019%20%2B%20TypeScript-3178C6?logo=react&logoColor=white" />
  <img alt="Vite" src="https://img.shields.io/badge/Build-Vite-646CFF?logo=vite&logoColor=white" />
  <img alt="PostgreSQL" src="https://img.shields.io/badge/Database-PostgreSQL-4169E1?logo=postgresql&logoColor=white" />
  <img alt="Gemini with google-genai" src="https://img.shields.io/badge/Optional%20AI-Gemini%20%2F%20google--genai-8E75B2?logo=googlegemini&logoColor=white" />
  <img alt="Pytest" src="https://img.shields.io/badge/Tests-pytest%20%7C%20Vitest-6B4FBB" />
</p>

<p align="center">
  <a href="https://talentsync.meghnatomar.live"><strong>Open TalentSync</strong></a> ·
  <a href="https://api.talentsync.meghnatomar.live/health">API health</a> ·
  <a href="docs/README.md">Technical documentation</a> ·
  <a href="https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform">Source repository</a>
</p>
<p align="center"><em>Deployed and manually smoke-tested on 2026-12-14. Availability is owner-controlled; this does not claim unrestricted public launch clearance.</em></p>

---

## Why TalentSync

Keyword-only screening can miss transferable skills and gives candidates little explanation for a score. TalentSync combines a deterministic resume-analysis pipeline with semantic job matching, evidence-linked skill extraction, and optional generative career guidance. Its goal is to make the analysis understandable and useful to both candidates and recruiters.

The AI features are optional. Resume Coach and Career Roadmap run only after a candidate grants separate, purpose-specific consent. Their output is advisory: it does not set or change ATS scores and is validated before it is saved.

> **Decision support, not a hiring decision.** Scores and recommendations are signals for human review. They are not guarantees of suitability and should not be used as the sole basis for employment decisions.

## Capabilities

| Workspace | Implemented capabilities |
|---|---|
| **Candidate** | Private PDF uploads and versions; extraction-quality feedback; saved, immutable analyses; skill evidence and gaps; explainable ATS components; sample-job matches; analysis comparison and history; profile and account-data controls. |
| **Recruiter** | Job creation and lifecycle; editable rule-based job requirement suggestions; bounded batch resume screening; per-file status and retry; explainable ranking and re-scoring; candidate comparison; job analytics; formula-safe CSV export. |
| **Career intelligence** | Consent-gated Gemini Resume Coach and Career Roadmap; schema-constrained JSON; server-side Pydantic validation; saved generations; persisted recommendation, milestone, and checklist progress. |
| **Reliability and privacy** | Role and owner checks; Argon2id password hashing; opaque cookie sessions; optional Google OIDC authorization-code sign-in with state, nonce, and S256 PKCE; CSRF header and explicit CORS checks; bounded PDF/OCR processing; structured errors; health and readiness endpoints; database migrations; automated backend and frontend tests. |

## Engineering achievements at a glance

| Area | Verified result | Evidence and scope |
|---|---:|---|
| API surface | **58 business operations; 61 active operations total** | Generated OpenAPI operation count; total includes `/`, `/health`, `/ready` and excludes five compatibility routes. See [API reference](docs/API.md). |
| Persistent model | **14 tables · 5 Alembic migrations** | SQLAlchemy model metadata and migrations `0001`–`0005`. See [database design](docs/DATABASE.md). |
| Skill vocabulary | **243 canonical skills · 316 normalization mappings** | Current controlled vocabulary; mappings include canonical spellings and aliases. See [NLP architecture](docs/ARCHITECTURE.md#skill-extraction-and-normalization). |
| Job retrieval corpus | **2,277 jobs · 384-dimensional embeddings** | Shipped sample corpus and aligned exact FAISS index. Jobs are sample records, not live vacancies. |
| Skill benchmark | **94.53% held-out micro F1** | 80 held-out samples from the owner-reviewed benchmark; not real-applicant accuracy. |
| Retrieval benchmark | **62.67% Precision@5 with FAISS** | 15 benchmark profiles and 248 owner-reviewed relevance judgments; production TF-IDF baseline was 46.67%. |
| Warm retrieval timing | **32.997 ms P95** | Controlled local retrieval-only benchmark; not full API or cloud latency. |
| Validation | **272 backend + 44 frontend tests passed** | Verified historical Linux CI baseline; four opt-in Gemini cases skipped. Latest deployment-branch CI also passed, but its exact counts are not available in the retained local report. |
| Browser and accessibility | **46 journey checkpoints; 68 checks; zero axe violations** | Historical Linux browser baseline across 28 page views; not manual screen-reader certification. |

Read [the evaluation reports](docs/README.md#evaluation-and-quality) for methodology, known limitations, and reproducibility details. Automated test pass rates are not model-quality metrics.

### How a candidate analysis works

```mermaid
flowchart LR
    A[PDF upload] --> B[File and page validation]
    B --> C[PDF text extraction]
    C --> D{Text quality}
    D -->|Needs OCR and enabled| E[Bounded OCR]
    D -->|Usable text| F[Normalize and extract skills]
    E --> F
    F --> G[Evidence-backed skill details]
    G --> H[Deterministic ATS components]
    G --> I[Semantic resume and job similarity]
    I --> J[FAISS sample-job retrieval]
    J -->|Unavailable| K[TF-IDF fallback]
    H --> L[Saved analysis and explanation]
    I --> L
    K --> L
    L --> M{Candidate requests optional AI?}
    M -->|No| N[Analysis remains usable without Gemini]
    M -->|Yes, after feature consent| O[Gemini feedback or roadmap]
    O --> P[Validate structured output]
    P --> Q[Persist generation and progress]
```

**Deterministic work** includes PDF validation and extraction, controlled-vocabulary skill detection, ATS component calculation, sample-job ranking, and progress persistence. **Generative work** is limited to explicitly requested Coach and Roadmap calls after consent. Coach receives minimized resume text; Roadmap receives role, skill gaps, and learning inputs rather than the resume text.

### ATS scoring and matching

The stored, versioned ATS formula combines three bounded components:

| Component | Weight | What it represents |
|---|---:|---|
| Semantic similarity | 40% | Sentence-Transformer similarity between the resume and target job text |
| Skill overlap | 30% | Coverage of the job's extracted required skills |
| Resume quality heuristic | 30% | A deterministic content-quality heuristic, not a probability or model confidence |

Job recommendations use the shipped sample-job dataset. The retrieval method is recorded with results. FAISS plus Sentence Transformers is the normal semantic path; TF-IDF is the explicit fallback when FAISS or its index is unavailable. A fallback result is labelled so it is not presented as semantic retrieval.

## Architecture

```mermaid
flowchart TB
    Browser[React 19 and TypeScript]
    API[FastAPI application]
    Auth[Session auth, roles, CSRF, CORS]
    Routers[Auth, resume, analysis, consent and recruiter routers]
    Resume[PDF parsing and bounded OCR]
    Skills[Text cleanup and controlled skill extraction]
    Score[ATS scoring and explanation]
    Search[Sentence Transformers and FAISS]
    Fallback[TF-IDF fallback]
    Gemini[Optional Gemini via google-genai]
    Validate[Pydantic response validation]
    DB[(PostgreSQL through SQLAlchemy and Alembic)]
    Files[(Private generated-key PDF storage)]

    Browser -->|Cookie session, JSON, CSRF header| API
    API --> Auth
    API --> Routers
    Routers --> Resume --> Skills
    Skills --> Score
    Skills --> Search
    Search -->|Unavailable| Fallback
    Routers -->|Explicit consent and user action| Gemini --> Validate
    Routers --> DB
    Validate --> DB
    Resume --> Files
```

The React application in `frontend/` is the canonical product interface. `app/streamlit_app.py` is a legacy local demo. It is not the authenticated candidate or recruiter workflow and should not be exposed as a public service.

### Technology choices

| Layer | Technologies | Role in this repository |
|---|---|---|
| Frontend | React 19, TypeScript, Vite, React Router, TanStack Query, Axios, Recharts | Responsive candidate and recruiter workflows, typed API access, and client-side data state |
| Backend | Python, FastAPI, Pydantic | Request validation, API envelopes, role-based routes, and application services |
| Persistence | PostgreSQL, SQLAlchemy 2, Alembic | User, resume, analysis, recruiter, consent, and saved AI-result records |
| Resume/NLP | pdfplumber, PyMuPDF, pypdf, optional EasyOCR, NLTK, project skill vocabulary | Bounded extraction, text normalization, and evidence-bearing skill details |
| Matching | Sentence Transformers, FAISS, scikit-learn TF-IDF | Semantic similarity and a labelled retrieval fallback |
| Optional generation | Google Gemini through `google-genai` | Consent-gated feedback and learning-roadmap generation |
| Deployment | Docker Compose, Caddy, Vercel, Azure VM, Neon PostgreSQL | Owner-reported deployed topology; see [deployment record](docs/DEPLOYMENT.md) |
| Quality | pytest, Vitest, Testing Library, Oxlint, TypeScript | Backend, frontend, and static quality checks |

## Get started

The steps below are for local development. Production deployment uses the repository's Docker Compose/Caddy configuration and the owner-reported Vercel/Azure/Neon topology documented in [Deployment](docs/DEPLOYMENT.md).

### Prerequisites

- Git
- Python 3.11–3.13 (the project’s recent test runs use Python 3.12)
- Node.js 22 LTS and npm compatible with the committed frontend lockfile
- PostgreSQL (the project has run against PostgreSQL 16 and 18)
- Network access on first use to download the configured embedding model; EasyOCR may download model files if scanned pages require OCR

### 1. Clone and create the Python environment

```bash
git clone https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform.git
cd talentsync-ai-resume-screening-platform
python -m venv .venv
```

Activate the environment and install the backend dependencies:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m nltk.downloader stopwords wordnet
```

```bash
# macOS / Linux
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m nltk.downloader stopwords wordnet
```

NLTK stopwords and WordNet keep text-cleaning behavior aligned with the shipped job index. Missing corpora can cause readiness to report a degraded cleaning mode.

### 2. Configure the local backend

```powershell
# Windows PowerShell, repository root
Copy-Item .env.example .env
```

Set `DATABASE_URL` to a PostgreSQL database and credentials you control. `GEMINI_API_KEY` is optional; deterministic analysis and matching do not require it. Keep `.env` local and private.

The application uses Alembic migrations. **Inspect the configured database and current revision before applying migrations**; see [Database setup and migrations](docs/DATABASE.md) and the [Windows setup guide](docs/LOCAL_SETUP.md). The README does not assume that a database exists or that it is safe to alter.

### 3. Start the API

```powershell
# From the repository root with the virtual environment active
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000
```

On macOS/Linux, use `uvicorn backend.main:app --reload --port 8000` inside the active virtual environment.

| Local URL | Purpose |
|---|---|
| `http://localhost:8000/docs` | Interactive OpenAPI docs in development |
| `http://localhost:8000/health` | Process liveness |
| `http://localhost:8000/ready?check=true` | Database, migration, retrieval, and optional AI readiness |

`/health` does not imply that the database or retrieval index is ready. Check `/ready` separately.

### 4. Start the frontend

Open a second terminal:

```powershell
Set-Location frontend
npm ci
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173`. The frontend API base defaults to `http://localhost:8000`; configure `VITE_API_BASE_URL` in `frontend/.env` only when the API is elsewhere.

### 5. Try the workflows

1. Register as a candidate, upload a PDF, and inspect extraction quality and the analysis breakdown.
2. Review evidence-backed skills, gaps, semantic matching, and sample-job recommendations.
3. Grant separate consent before requesting Resume Coach feedback or a Career Roadmap.
4. Reopen saved generations and update recommendation or checklist progress.
5. Register as a recruiter in a separate session, create a job, screen candidate PDFs, compare results, and inspect export/analytics.

The [workflow testing handbook](docs/WORKFLOW_TESTING_HANDBOOK.md) contains the detailed manual walkthrough. For the owner-reported deployed environment and its manual acceptance results, see [deployment and smoke-test record](docs/DEPLOYMENT.md#deployed-environment-owner-reported).

## API at a glance

All APIs use a common JSON response envelope. State-changing requests require the `X-Requested-With: XMLHttpRequest` header. The current OpenAPI schema is served at `/docs` in development.

| Capability | Main routes |
|---|---|
| Health/readiness | `GET /health`, `GET /ready`, `GET /` |
| Authentication and account | `/auth/register`, `/auth/login`, `/auth/logout`, `/auth/me`, `/auth/me/export`, `/auth/password`, `/auth/logout_all` |
| Candidate resumes | `/resumes` and resume-version routes |
| Candidate analysis | `/analyses`, `/analyses/compare`, and analysis detail routes |
| Optional AI and consent | `/consents`, `/consents/history`, `/ai/resume_feedback`, `/ai/career_roadmap`, and saved-result/progress routes |
| Recruiter screening | `/jobs`, `/jobs/parse`, job candidates, rescore, compare, analytics, CSV export, and `/screenings` |
| Compatibility endpoints | `/upload_resume`, `/analyze_resume`, `/rank_candidates`, `/resume_feedback`, `/career_roadmap` |

See the full [API reference](docs/API.md) for methods, request fields, permissions, and error codes.

## Environment configuration

The backend reads the root `.env`; the frontend reads `frontend/.env`. Never commit either local file. The supported variables, defaults, and development/production notes are documented in [Configuration reference](docs/CONFIGURATION.md); safe placeholders are in [.env.example](.env.example) and [frontend/.env.example](frontend/.env.example).

Key settings include `DATABASE_URL`, `STORAGE_DIR`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `APP_ENV`, `SESSION_COOKIE_SECURE`, `CORS_ORIGINS`, `RETRIEVAL_BACKEND`, upload bounds, and `VITE_API_BASE_URL`.

## Quality checks

From the repository root, with the project virtual environment active:

```powershell
python -m pytest tests -q -rs --basetemp=./.pytest_tmp
python tests\evaluate_skill_extraction.py
```

From `frontend/`:

```bash
npm run lint
npm test
npm run build
```

GitHub Actions runs the full backend suite against a disposable PostgreSQL service, frontend tests with coverage, lint, and a production build. A separate workflow runs the Playwright candidate/recruiter journeys and axe/keyboard audit against disposable PostgreSQL and isolated test fixtures. The standard suite mocks Gemini; live Gemini checks remain opt-in and may consume provider quota. Current and historical pass/skip counts are recorded in the [engineering log](docs/ENGINEERING_LOG.md). For local browser prerequisites and safe database setup, use the [workflow handbook](docs/WORKFLOW_TESTING_HANDBOOK.md).

### Skill extraction benchmark

The Phase 2A deterministic extractor baseline scored **96.08% held-out precision, 93.04% recall, 94.53% micro F1, 88.79% macro F1, and 81.25% exact-set accuracy** on 80 held-out evaluation samples from a 100-example benchmark dataset. All excerpts are synthetic, taxonomy-aware, and owner-reviewed after AI-assisted annotation; extractor predictions were not consulted, but there was no independent second annotator. Because the held-out results and examples are now visible, this is not a fresh blind test, and these figures do not represent real-world accuracy. See the [complete methodology, confidence intervals, category results, and error inventory](evaluation_results/phase2a/skill_extraction_benchmark.md).

Reproduce the frozen evaluation from the repository root with the existing virtual environment:

```powershell
.\.venv\Scripts\python.exe tests\evaluate_skill_extraction_benchmark.py --confirm-frozen --json
.\.venv\Scripts\python.exe tests\evaluate_skill_extraction_benchmark.py --confirm-frozen --markdown
```

### Semantic retrieval benchmark (Phase 2B)

The frozen controlled offline benchmark uses 15 hand-authored candidate profiles, 198 owner-approved pooled recommendation judgments, and a complete five-job × ten-candidate recruiter matrix (50 judgments). The benchmark profiles are synthetic; labels were AI-assisted and owner-reviewed, with no independent second reviewer. The judgments are now visible and must not be treated as a fresh blind set after tuning.

| Recommendation ranker | P@5 | MRR@5 | NDCG@5 |
|---|---:|---:|---:|
| Production TF-IDF fallback | 46.67% | 59.33% | 53.57% |
| Sentence Transformer + FAISS | 62.67% | 78.33% | 62.08% |
| Shared-clean-input TF-IDF | 58.67% | — | 62.64% |

FAISS improved P@5 by 16.00 percentage points (34.29% relative) over the production TF-IDF baseline, but shared-clean-input TF-IDF was 0.56 points higher on NDCG@5. FAISS HitRate@5 was 93.33%; Judged Recall@5 was 46.65% over the reviewed pool, **not** all 2,277 indexed jobs. The recruiter combined ATS ranker had P@1 100%, NDCG@5 97.19%, and MAP 95.83%; semantic-only ranked higher on NDCG@5 (97.44%) and MAP (98.67%). Each of the five evaluated recruiter jobs has a particularly strong specialist candidate, limiting generalization.

On the local Windows 11 / CPython 3.12 retrieval microbenchmark (300 warm timed calls per system), FAISS warm P95 was 33.00 ms versus 796.13 ms for production TF-IDF: about 24.13× lower latency (95.86% reduction). This is retrieval-only timing, not end-to-end latency, throughput, or production capacity. The TF-IDF paths fit their vectorizers during retrieval; precomputed implementations may perform differently. FAISS and exact cosine agreed on top-five set and order for 15/15 profiles, which validates index consistency, not relevance.

The recommendation bootstrap intervals are degenerate because 15 profiles occupy 15 distinct role strata. A separate exploratory unstratified sensitivity analysis is reported alongside them; neither analysis establishes real-world statistical significance. The evaluated model revision is recorded but not pinned by production. See the [full results](evaluation_results/phase2b/PHASE2B_FULL_RESULTS.md), [compact metrics](evaluation_results/phase2b/PHASE2B_METRICS_SUMMARY.md), and [methodology and reproduction guide](docs/PHASE2B_RETRIEVAL_EVALUATION.md).

## Security, privacy, and limitations

- Passwords use Argon2id. Sessions use opaque HttpOnly cookies; the database stores a hash of the session token.
- Mutating API requests require a CSRF header. CORS uses explicit origins and does not allow wildcard origins with credentials.
- Uploaded PDFs are size/page bounded, stored under generated keys outside the web root, and scoped to the owning account or recruiter job. Parser and OCR quality varies with document layout.
- AI is optional and gated by separate consent. Requests are minimized by purpose; structured outputs are validated. AI suggestions are not verified facts and must be reviewed.
- Request-rate counters are in process memory. Running multiple workers does not share those counters; see [Threat model](docs/THREAT_MODEL.md).
- Email verification and self-service password reset are not implemented. A signed-in user can change their password.
- The shipped job corpus and retrieval index are sample data. Confirm third-party resume-dataset redistribution rights before republishing the corpus.
- A removed resume file may remain in older Git history; ordinary file removal does not erase history. History rewriting requires a separate owner decision.
- There is no `LICENSE` file. No reuse or redistribution permission should be assumed until the project owner selects a license.

These are implemented controls and known limitations, not a security certification or compliance claim. Review [Security and privacy](docs/SECURITY_PRIVACY.md), [Threat model](docs/THREAT_MODEL.md), and [deployment operations](docs/DEPLOYMENT.md).

## Deployment status

TalentSync was deployed and manually smoke-tested on **2026-12-14**. The owner-reported URLs are [talentsync.meghnatomar.live](https://talentsync.meghnatomar.live) and [api.talentsync.meghnatomar.live](https://api.talentsync.meghnatomar.live/health). The owner observed eight candidate/recruiter workflows, persistence across an API-container restart, an OCR path using test input, and a live Gemini request. These observations are not load testing, a service-level guarantee, or proof of unrestricted public-launch approval. Resume/job dataset provenance and public-use rights remain unresolved; consult the [deployment record and release limitations](docs/DEPLOYMENT.md#deployed-environment-owner-reported).

### Measured evaluation, not marketing claims

- **Skill extraction:** 94.53% held-out micro F1 and 65/80 exact matches on owner-reviewed, taxonomy-aware evaluation samples. The results are visible and no longer constitute a blind holdout; no independent second annotator or real-world applicant sample was used.
- **Semantic retrieval:** FAISS Precision@5 was 62.67% versus 46.67% for the production TF-IDF fallback, a 16 percentage-point absolute and 34.29% relative increase on the reviewed relevance judgments. Shared-clean-input TF-IDF reached 58.67% Precision@5 and 62.64% NDCG@5, slightly above FAISS's 62.08% NDCG@5.
- **Retrieval timing:** FAISS warm P95 was 32.997 ms versus 796.127 ms for the production TF-IDF implementation in a 300-call-per-system local benchmark (95.86% lower, approximately 24.13×). This excludes API, network, cloud, cold-start, and concurrency costs.

See [Phase 2A methodology and results](evaluation_results/phase2a/skill_extraction_benchmark.md), [Phase 2B full report](evaluation_results/phase2b/PHASE2B_FULL_RESULTS.md), and the [technical architecture](docs/ARCHITECTURE.md). The historical engineering log records the environment and verification run for each result.

## Repository map

```text
backend/                 FastAPI app, routers, settings, security, services, persistence
matching/                ATS scoring, semantic similarity, skill gaps
pdf_parser/              PDF extraction and OCR strategy
preprocessing/           Text cleaning, skill extraction, normalization, categorization
retrieval/                FAISS index and search helpers
utils/                    Compatibility helpers, explanations, and domain utilities
frontend/src/              React application, routes, pages, components, API client
migrations/versions/       Ordered Alembic schema migrations
tests/                     Backend tests and skill extraction evaluation
tests/manual/              Opt-in live Gemini/API checks
datasets/                  Sample resume/job corpus used by local workflows
faiss_index/               Shipped sample-job retrieval index and metadata
docs/                       Setup, API, database, security, testing, operations, history
notebooks/                  Project exploration and parser/preprocessing notebooks
app/                        Legacy Streamlit demo
```

Generated environments, caches, local databases, uploaded resumes, logs, and backups are excluded by `.gitignore`.

## Documentation map

Start at the [documentation index](docs/README.md). Useful paths:

- [Windows local setup](docs/LOCAL_SETUP.md) · [Configuration reference](docs/CONFIGURATION.md) · [Database](docs/DATABASE.md)
- [API reference](docs/API.md) · [Testing](docs/TESTING.md) · [Workflow testing handbook](docs/WORKFLOW_TESTING_HANDBOOK.md)
- [Operations](docs/OPERATIONS.md) · [Security and privacy](docs/SECURITY_PRIVACY.md) · [Threat model](docs/THREAT_MODEL.md) · [Deployment](docs/DEPLOYMENT.md)
- [System architecture and diagrams](docs/ARCHITECTURE.md) · [Portfolio showcase brief](docs/PORTFOLIO_SHOWCASE.md)
- [Skill extraction evaluation](docs/SKILL_EXTRACTION_EVALUATION.md) · [Engineering log](docs/ENGINEERING_LOG.md) · [Historical baseline audit](docs/BASELINE_AUDIT.md)
- [PDF parser guide](pdf_parser/README.md) · [Preprocessing guide](preprocessing/README.md) · [Retrieval guide](retrieval/README.md) · [Backend guide](backend/README.md)

## Contributing and attribution

Keep changes focused, preserve existing work, and include tests for behavior changes. Before proposing changes, run the relevant checks and inspect `git diff --check`. Follow the documented security and privacy boundaries when using resume data.

Repository maintainer: [@MeghnaTomar17](https://github.com/MeghnaTomar17). The repository currently has no `CONTRIBUTING.md`, `SECURITY.md`, or `LICENSE` file; security concerns can be reported through the [GitHub repository](https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform).

---

<p align="center"><sub>Built to make resume analysis more explainable and career progress more actionable.</sub></p>
