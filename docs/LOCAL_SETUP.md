# Local Setup — Windows (PowerShell)

Every step says **where** it runs. Use one PowerShell window for the backend and a second one for the frontend.
Repository folder used below: `C:\dev\talentsync-ai-resume-screening-platform` — replace it with wherever you cloned the repository.

## 1. Prerequisites (install once)

| Tool | Version | Check (PowerShell) |
|---|---|---|
| Git | any recent | `git --version` |
| Python | **3.11, 3.12 or 3.13** (3.12 is what the test suite was run on). 3.10 does **not** work. | `py -3.12 --version` |
| Node.js | 22 LTS (npm from the Node distribution) | `node --version` |
| PostgreSQL | 16 or 18 (16 used in the recorded CI-style checks; the local owner database uses 18) | `psql --version` |

Install PostgreSQL with the official Windows installer (EnterpriseDB). Remember the password you choose for the `postgres` superuser. The installer starts the service automatically (service name `postgresql-x64-16`).

## 2. Get the code

PowerShell, any folder:

```powershell
git clone https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform.git C:\dev\talentsync-ai-resume-screening-platform
cd C:\dev\talentsync-ai-resume-screening-platform
git log --oneline -3
```

## 3. Create the database (once)

PowerShell, any folder. `psql` asks for the `postgres` password you chose at install time.
Choose your own password instead of `CHANGE_ME` and use the same value in `.env` (step 5).

```powershell
psql -U postgres -h localhost -c "CREATE USER talentsync WITH PASSWORD 'CHANGE_ME';"
psql -U postgres -h localhost -c "CREATE DATABASE talentsync OWNER talentsync;"
```

If `psql` is not found, use its full path, e.g. `& 'C:\Program Files\PostgreSQL\16\bin\psql.exe' -U postgres -h localhost ...`.

## 4. Backend environment (once)

PowerShell, in `C:\dev\talentsync-ai-resume-screening-platform`:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Then download the two small NLTK word lists the job index was built with (about 11 MB, once per Windows user):

```powershell
python -m nltk.downloader stopwords wordnet
```

Without them the app still works, but resume text is cleaned differently from the indexed jobs, so job recommendations are less accurate and `/ready` reports `"status": "degraded"` with `text_cleaning.matches_index: false`.

If activation is blocked: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then activate again.
The install is large (PyTorch, EasyOCR) and can take 10–20 minutes.

## 5. Configuration (once)

PowerShell, in the repository folder:

```powershell
Copy-Item .env.example .env
notepad .env
```

Set at least:

| Variable | Value |
|---|---|
| `DATABASE_URL` | `postgresql+psycopg://talentsync:YOUR_PASSWORD@localhost:5432/talentsync` |
| `GEMINI_API_KEY` | optional — leave empty to run without the AI Coach/Roadmap |

All other variables have working defaults; each is explained in `.env.example`. **Never commit `.env`.**

## 6. Create the tables (first time, and after every `git pull` that adds a migration)

PowerShell, repository folder, venv active:

```powershell
alembic upgrade head
alembic current          # should print: 0004 (head)
```

## 7. Run the backend

PowerShell window 1, repository folder, venv active:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000
```

- API docs: http://localhost:8000/docs
- Liveness: http://localhost:8000/health
- Readiness (runs the FAISS check; first call takes ~10 s): http://localhost:8000/ready?check=true

The first resume analysis downloads the embedding model `all-MiniLM-L6-v2` (~90 MB) from Hugging Face; later runs use the local cache.

**If `/ready?check=true` shows `"faiss": "unavailable"`** (FAISS cannot load on this machine — see `docs/BASELINE_AUDIT.md` §7), the API keeps working with keyword (TF-IDF) matching and says so in every analysis. To skip FAISS entirely, set `RETRIEVAL_BACKEND=tfidf` in `.env`. Please send the output of these commands to the team:

```powershell
python -c "import sys, platform; print(sys.version, platform.platform())"
python -c "import numpy, faiss; print(numpy.__version__, faiss.__version__)"
python -c "import faiss, torch; print('faiss then torch OK')"
python -c "import torch, faiss; print('torch then faiss OK')"
python -X faulthandler -c "from sentence_transformers import SentenceTransformer; import faiss; print('ok')"
```

## 8. Run the frontend

PowerShell window 2, folder `C:\dev\talentsync-ai-resume-screening-platform\frontend`:

```powershell
npm ci
Copy-Item .env.example .env      # VITE_API_BASE_URL=http://localhost:8000
npm run dev
```

Open http://localhost:5173. Use `localhost` (not `127.0.0.1`) in the browser so the session cookie and the API share the same site.

## 9. Try it

1. Register as a **Candidate**, upload `sample_resume\sample.pdf`, review the analysis, open Analysis History.
2. Career Coach asks for consent before anything is sent to Gemini.
3. Sign out, register a second account as **Recruiter**, create a job (use *Suggest requirements*), upload a few resumes on the job page, open a candidate, compare two, check Analytics and Export CSV.

## 10. Tests

PowerShell, repository folder, venv active:

```powershell
python -m pytest tests -q -rs --basetemp=./.pytest_tmp
python tests\evaluate_skill_extraction.py
cd frontend; npm run lint; npm test; npm run build
```

`npm test` runs the Vitest unit tests (no backend needed). Optional Playwright browser scripts are in `frontend\e2e\journey.cjs` (candidate and recruiter journeys) and `frontend\e2e\a11y.cjs` (axe and keyboard audit). They are not included in the normal frontend dependency lockfile; read the prerequisites and instructions at the top of each script before running them against an isolated test database and storage directory.

The backup/restore test in `tests\test_hardening.py` runs only on PostgreSQL with `pg_dump` on PATH (add `C:\Program Files\PostgreSQL\16\bin` to PATH for that session); on SQLite it is skipped.

The backend tests use a temporary SQLite database by default. To run them on PostgreSQL, create an **empty, separate** database (its data is deleted by the tests) and set:

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://talentsync:YOUR_PASSWORD@localhost:5432/talentsync_test"
python -m pytest tests -q
Remove-Item Env:TEST_DATABASE_URL
```

## 11. Stopping

Press `Ctrl+C` in each PowerShell window. PostgreSQL keeps running as a Windows service (stop it in *Services* if you want).

## 12. Updating from GitHub

PowerShell, repository folder:

```powershell
git status                     # must be clean; commit or stash your own changes first
git pull
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
cd frontend; npm ci
```

A `git pull` does not install packages, run migrations or create `.env` — run the steps above.

## 13. Common problems

| Symptom | Fix |
|---|---|
| `/ready` → database `unavailable` | PostgreSQL service not running, or wrong password/port in `DATABASE_URL` |
| `/ready` → database `not_migrated` | Run `alembic upgrade head` |
| `/ready` → `degraded` with `text_cleaning.matches_index: false` | Run `python -m nltk.downloader stopwords wordnet`, then restart the API |
| `python -m nltk.downloader` hangs or fails behind a proxy | Download `stopwords.zip` and `wordnet.zip` from https://github.com/nltk/nltk_data/tree/gh-pages/packages/corpora and unzip both into `%APPDATA%\nltk_data\corpora\` |
| Sign-in works but every page returns to the login screen | Open the app at `http://localhost:5173` (not `127.0.0.1`); check `CORS_ORIGINS` in `.env` contains the exact frontend address |
| `403 csrf_header_missing` from a script or Postman | Add the header `X-Requested-With: XMLHttpRequest` to POST/PUT/DELETE requests |
| `pip install` fails on Python 3.10 | Use Python 3.11–3.13 |
| API exits immediately when analysing (old setup without the probe) | Set `RETRIEVAL_BACKEND=tfidf` and report the diagnostic output from step 7 |
| Coach says the AI service failed | `GEMINI_API_KEY` missing/invalid or no internet; core analysis still works |

## 14. Backups and maintenance

See [OPERATIONS.md](OPERATIONS.md): `python -m backend.maintenance backup | restore | purge | check-storage`. For the complete variable list, see [CONFIGURATION.md](CONFIGURATION.md).

## What is intentionally not in Git

`.env`, `frontend/.env`, `.venv/`, `frontend/node_modules/`, `frontend/dist/`, `storage/` (uploaded resumes), `uploads/`, `logs/`, `backups/`, local databases, model caches (the embedding model is downloaded to the Hugging Face cache on first use). `temp_resume.pdf` was removed from tracking (it is a real person's resume).
