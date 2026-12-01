# TalentSync AI — Owner Handoff

Everything needed to run the release candidate on a separate Windows laptop. Commands are for **Windows PowerShell**. Longer explanations: [docs/LOCAL_SETUP.md](docs/LOCAL_SETUP.md).

## 1. Repository

| | |
|---|---|
| Repository | https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform |
| Branch | `phases-7-8` (based on `main` @ `c9df5d8`, which holds phases 0–6) |
| Verified commit | `7a69314` (see §16); later commits on the branch are documentation only |

Release status: **release candidate for local use.** Automated checks listed in §16 passed. Both opt-in real Gemini integration tests passed on 2026-11-29 with synthetic inputs. It has **not** been deployed to a server, and setup on Windows has **not** been verified. Details in §17.

## 2. Prerequisites (install once)

| Tool | Version | Verified with | Check |
|---|---|---|---|
| Git | any recent | 2.x | `git --version` |
| Python | 3.11, 3.12 or 3.13 (**not** 3.10) | 3.12.3 | `py -3.12 --version` |
| Node.js | 22 LTS (Vite needs 20.19+ or 22.12+) | 22.23.5 (npm 10.9.9) | `node --version` |
| PostgreSQL | 16 (15+ should work) | 16.15 | `psql --version` |

PostgreSQL: use the EnterpriseDB Windows installer, remember the `postgres` password, keep the default port 5432. It installs the Windows service `postgresql-x64-16`, which starts automatically. If `psql` is not found, add `C:\Program Files\PostgreSQL\16\bin` to PATH (or call it with the full path).

## 3. Get the code

```powershell
git clone https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform.git C:\dev\talentsync
cd C:\dev\talentsync
git switch phases-7-8
git log --oneline -3
```

Already cloned? See §13.

## 4. Create the database (once)

Pick your own password instead of `CHANGE_ME` (use the same one in §6):

```powershell
psql -U postgres -h localhost -c "CREATE USER talentsync WITH PASSWORD 'CHANGE_ME';"
psql -U postgres -h localhost -c "CREATE DATABASE talentsync OWNER talentsync;"
# only for running the backend tests on PostgreSQL (optional, its data is wiped by the tests):
psql -U postgres -h localhost -c "CREATE DATABASE talentsync_test OWNER talentsync;"
```

## 5. Backend environment (once)

Repository folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
python -m pip install --upgrade pip
pip install -r requirements.txt      # large (PyTorch, EasyOCR): 10-20 minutes
python -m nltk.downloader stopwords wordnet
```

The NLTK word lists (≈ 11 MB) are what the shipped job index was built with; without them `/ready` says `degraded` and job matching is less accurate (§14).

## 6. Configuration (once)

```powershell
Copy-Item .env.example .env
notepad .env
Copy-Item frontend\.env.example frontend\.env
```

| Variable (`.env`) | Purpose | You must set it? |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://talentsync:YOUR_PASSWORD@localhost:5432/talentsync` | **Yes** |
| `GEMINI_API_KEY` | Enables the optional AI Coach and Roadmap (Google AI Studio key) | Optional |
| `APP_ENV` | `development` locally; `production` only on a real server (docs/DEPLOYMENT.md) | No |
| `SESSION_COOKIE_SECURE` | `true` only when served over HTTPS | No |
| `CORS_ORIGINS` | Browser addresses allowed to call the API (default: `http://localhost:5173`, `http://127.0.0.1:5173`) | No |
| `STORAGE_DIR` | Private folder for uploaded resume PDFs (default `storage`) | No |
| `RETRIEVAL_BACKEND` | `faiss` (default) or `tfidf` if FAISS cannot load on the machine | Only if FAISS fails (§14) |
| Others | Limits, timeouts, retention; each one is explained in `.env.example` | No |

`frontend\.env`: `VITE_API_BASE_URL=http://localhost:8000` (no change needed locally).

Never commit `.env` or `frontend\.env` (both are in `.gitignore`).

## 7. Create the tables

Venv active, repository folder (also after every `git pull` that adds a migration):

```powershell
alembic upgrade head
alembic current          # expected: 0004 (head)
```

## 8. Model and index

Nothing to run by hand:

- The FAISS job index is in Git (`faiss_index/`, 2,277 jobs from `datasets/jobs.csv`).
- The embedding model `all-MiniLM-L6-v2` (~90 MB) downloads from Hugging Face on the first analysis and is cached in your user profile.
- EasyOCR downloads its model the first time a scanned PDF needs OCR.

Optional rebuild of the index (≈ 1.5 minutes on 2 cores; only after changing `datasets/jobs.csv`): `python build_index.py`. With the NLTK word lists installed the result is identical to the committed index.

## 9. Run

PowerShell window 1 (repository folder, venv active):

```powershell
uvicorn backend.main:app --reload --port 8000
```

PowerShell window 2:

```powershell
cd C:\dev\talentsync\frontend
npm ci
npm run dev
```

| URL | What |
|---|---|
| http://localhost:5173 | The app (use `localhost`, not `127.0.0.1`) |
| http://localhost:8000/docs | API documentation |
| http://localhost:8000/health | Liveness |
| http://localhost:8000/ready?check=true | Readiness (first call ≈ 10 s) |

Health check from PowerShell:

```powershell
Invoke-RestMethod http://localhost:8000/health | ConvertTo-Json
(Invoke-RestMethod "http://localhost:8000/ready?check=true").data | ConvertTo-Json -Depth 5
```

Expected: `"status": "alive"`, then `"status": "ready"` with `database.status = ok` and `retrieval.active_mode = faiss`.

## 10. Sample workflow

1. Register a **Candidate**, upload `sample_resume\sample.pdf`, open the analysis (score, why this score, skills with evidence, gaps, job matches). Upload a second version and compare in Analysis History.
2. Career Coach / Roadmap: shows a consent notice first; nothing is sent to Gemini before you agree (needs `GEMINI_API_KEY`).
3. Account & Privacy: profile, password change, data export, consent history, delete account.
4. Sign out, register a **Recruiter**, create a job (*Suggest requirements*), upload the PDFs in `frontend\e2e\fixtures`, open a candidate, compare two, look at Analytics, Export CSV, close the job.

## 11. Tests

Repository folder, venv active:

```powershell
python -m pytest tests -q
python tests\evaluate_skill_extraction.py
cd frontend; npm run lint; npm test; npm run build; cd ..
```

On PostgreSQL (also runs the backup/restore test):

```powershell
$env:PATH += ";C:\Program Files\PostgreSQL\16\bin"
$env:TEST_DATABASE_URL = "postgresql+psycopg://talentsync:YOUR_PASSWORD@localhost:5432/talentsync_test"
python -m pytest tests -q
Remove-Item Env:TEST_DATABASE_URL
```

Browser checks (backend and `npm run dev` running; from `frontend`):

```powershell
npm install --no-save playwright axe-core
npx playwright install chromium
node e2e\journey.cjs     # candidate + recruiter journeys
node e2e\a11y.cjs        # accessibility audit
```

Optional real Gemini check (uses your key and quota; the key must be in the environment, not only in `.env`):

```powershell
$env:RUN_GEMINI_LIVE = "1"; $env:GEMINI_API_KEY = "your-key"
python -m pytest tests\manual -q
Remove-Item Env:RUN_GEMINI_LIVE, Env:GEMINI_API_KEY
```

## 12. Stopping

`Ctrl+C` in both windows. PostgreSQL keeps running as a Windows service (stop it in *Services* if wanted).

## 13. Updating from GitHub

```powershell
git status                 # must be clean; commit or stash your own changes first
git fetch origin
git switch phases-7-8      # or main, once this branch is merged
git pull
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
cd frontend; npm ci
```

A pull never installs packages, runs migrations or creates `.env`.

## 14. Common errors and fixes

| Symptom | Fix |
|---|---|
| `pip install` fails on Python 3.10 | Use 3.11–3.13 (`py -3.12 -m venv .venv`) |
| `/ready` → database `unavailable` | PostgreSQL service stopped, or wrong password/port in `DATABASE_URL` |
| `/ready` → database `not_migrated` | `alembic upgrade head` |
| `/ready` → `degraded`, `text_cleaning.matches_index: false` | `python -m nltk.downloader stopwords wordnet`, restart the API. Behind a proxy: unzip `stopwords.zip` and `wordnet.zip` from github.com/nltk/nltk_data (gh-pages/packages/corpora) into `%APPDATA%\nltk_data\corpora\` |
| `/ready` → `degraded`, `retrieval.faiss: unavailable` | FAISS cannot load on this machine; the API uses keyword matching and says so. To skip FAISS: `RETRIEVAL_BACKEND=tfidf`. Please send the diagnostics in docs/LOCAL_SETUP.md §7 |
| Signed in, but every page returns to the login screen | Open http://localhost:5173 (not 127.0.0.1); `CORS_ORIGINS` must contain the exact address |
| `403 csrf_header_missing` from Postman/scripts | Add header `X-Requested-With: XMLHttpRequest` |
| `429 rate_limited` while testing | Wait a minute (sign-up 5/min, sign-in 10/min per address) |
| Coach/Roadmap: "The server has no Gemini API key…" | Set `GEMINI_API_KEY` in `.env`, restart the API |
| `npm ci` fails | Node 22 LTS required; delete `frontend\node_modules` and retry |
| API refuses to start: "Unsafe production configuration" | `APP_ENV=production` is set; use `development` locally |

## 15. Backups and maintenance

```powershell
python -m backend.maintenance backup --out backups          # needs pg_dump on PATH (or $env:PG_BIN)
python -m backend.maintenance restore backups\talentsync-YYYYMMDD-HHMMSS --yes
python -m backend.maintenance purge                         # old sessions / audit events
python -m backend.maintenance check-storage                 # files vs database
```

Backups contain every resume — keep them private. Schedules and details: [docs/OPERATIONS.md](docs/OPERATIONS.md).

## 16. Verification record

Environment: Linux (Ubuntu 24.04 container), Python 3.12.3, PostgreSQL 16.15, Node 22.23.5 / npm 10.9.9, Chromium via Playwright. Fresh clone of branch `phases-7-8`, new virtual environment from `requirements.txt`, `npm ci`, empty database, empty Hugging Face cache.

| Check | Result |
|---|---|
| `alembic upgrade head` on an empty database | `0003 (head)` (historical Phase 8 verification; migration 0004 is additive and is covered by the current SQLite migration tests) |
| `python -m pytest tests -q` (SQLite, NLTK corpora installed) | 263 passed, 3 skipped |
| same on PostgreSQL 16.15 with `pg_dump` on PATH | 264 passed, 2 skipped (the 2 opt-in live Gemini tests; run separately on 2026-11-29 and both passed) |
| `npm run lint` / `npm test` / `npm run build` | no findings / 34 passed / OK |
| `/ready?check=true` | `ready` (database `0003`, FAISS index valid, text cleaning `nltk`) |
| `e2e/journey.cjs` against the production build (`vite preview`) | 45 checks passed |
| `e2e/a11y.cjs` against the production build | 68 checks passed, 0 axe violations |
| `scripts/load_check.py` | 0 errors, analysis p95 1.4 s |
| `git status` after all of the above | clean |

Verified code commit: `7a69314` on `phases-7-8`. Later commits on the branch change documentation only (this record, the engineering log and docs/FINAL_REPORT.md). Full record: docs/ENGINEERING_LOG.md, Phase 8.

## 17. Known limitations

- **Not verified:** setup on Windows (all runs were on Linux); FAISS on Windows (falls back to keyword matching if it cannot load); ongoing Gemini availability beyond the successful synthetic live check; a production deployment; a screen-reader session by a person; OCR on real scanned resumes; load beyond a few concurrent users.
- `temp_resume.pdf` (a real person's resume) is still in old Git history. Removing it needs a history rewrite and force-push: **your decision**.
- `datasets/Resume/` (2,484 PDFs) and `datasets/resumes.csv` have been in Git since the first commit; they look like the public Kaggle resume dataset. Please confirm you may redistribute them.
- No email verification or password reset (password change while signed in works).
- Rate limits are per process (run one API worker).
- Gemini SDK migration: `backend/services/gemini_client.py` and legacy helper paths now use `google-genai`; live verification is recorded by `tests/manual/test_gemini_live.py`.
- The skill vocabulary and the job dataset are technology-focused; skill labels used for evaluation are unreviewed drafts.
- Full list: README "Known Limitations" and docs/THREAT_MODEL.md §5.

## 18. What is intentionally not in Git

`.env`, `frontend/.env`, `.venv/`, `frontend/node_modules/`, `frontend/dist/`, `storage/` (uploaded resumes), `uploads/`, `logs/`, `backups/`, local databases, the Hugging Face / EasyOCR / NLTK model caches, Python caches.

## 19. Values only you can supply

- PostgreSQL `postgres` password and the `talentsync` user password (`DATABASE_URL`).
- `GEMINI_API_KEY` (optional) from Google AI Studio.
- For a server: domain names, TLS certificates, the proxy and service setup (docs/DEPLOYMENT.md).
- Decisions: history rewrite for `temp_resume.pdf`; licence of `datasets/Resume`; merging `phases-7-8` into `main`.
