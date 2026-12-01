# Configuration Reference

This reference is derived from `backend/core/config.py`, `.env.example`, `frontend/.env.example`, and the current call sites. Values below are defaults or examples, not credentials. Keep local `.env` files private and do not paste them into logs, screenshots, or issue reports.

## Which files are read

| File | Read by | Purpose |
|---|---|---|
| Repository-root `.env` | Backend Pydantic settings | Database, security, upload, retrieval, and optional Gemini configuration |
| `frontend/.env` | Vite frontend | Browser-visible `VITE_*` build-time variables; never put server secrets here |
| `.env.example` | Developers | Safe local template with a database password placeholder and an empty Gemini key |
| `frontend/.env.example` | Developers | Local API base URL template |

The backend maps setting names to uppercase environment names. Explicit process environment values override `.env`. Settings declared in `Settings` can be overridden even when they are not pre-listed in `.env.example`.

## Core application and browser settings

| Variable | Default / example | Required? | Notes |
|---|---|---:|---|
| `APP_NAME` | `TalentSync API` | No | FastAPI title |
| `APP_DESCRIPTION` | `AI-Powered Resume Screening and Career Intelligence Platform` | No | FastAPI description |
| `APP_VERSION` | `1.0.0` | No | API metadata version |
| `APP_ENV` | `development` | No | Production startup validates secure cookie, HTTPS CORS, and PostgreSQL configuration; production hides interactive API docs |
| `API_HOST` | `0.0.0.0` | No | Used by `python -m backend.main`; a Uvicorn CLI `--host` argument takes precedence when supplied |
| `API_PORT` | `8000` | No | Used by `python -m backend.main`; a Uvicorn CLI `--port` argument takes precedence when supplied |
| `CORS_ORIGINS` | `["http://localhost:5173", "http://127.0.0.1:5173"]` | No locally; required to be explicit HTTPS origins in production | JSON list. Wildcard `*` is rejected when credentials are enabled |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Frontend default | Browser API origin, set in `frontend/.env`; values are bundled into frontend assets, so never place secrets in `VITE_*` variables |

## Database, files, and logs

| Variable | Default / example | Required? | Notes |
|---|---|---:|---|
| `DATABASE_URL` | Template: `postgresql+psycopg://talentsync:CHANGE_ME@localhost:5432/talentsync` | **Yes for a configured local installation** | SQLAlchemy URL. Use PostgreSQL for the application. SQLite is used by isolated automated tests, not as a production fallback. Never commit credentials |
| `STORAGE_DIR` | `storage` | No | Private generated-key PDF storage, outside the served frontend |
| `UPLOAD_DIR` | `uploads` | No | Working/compatibility upload path setting |
| `JOBS_DATASET_PATH` | `datasets/jobs.csv` | No | Sample job dataset path |
| `FAISS_INDEX_DIR` | `faiss_index` | No | Shipped FAISS index directory |
| `LOG_DIR` | `logs` | No | Parent of the rotating API log file |
| `LOG_FILE` | `talentsync-api.log` | No | Rotating log filename |
| `LOG_MAX_BYTES` | `1048576` | No | Per-file rotation threshold in bytes |
| `LOG_BACKUP_COUNT` | `5` | No | Number of rotated log files retained |

The code declares a local fallback `DATABASE_URL`, but it contains a weak development password. Configure a real local URL rather than relying on that default. In production, startup refuses SQLite and known placeholder/default passwords. Database creation and migrations are separate operator actions; inspect the target and its current contents first. See [Database](DATABASE.md) and [Local setup](LOCAL_SETUP.md).

## Authentication and retention

| Variable | Default | Notes |
|---|---:|---|
| `SESSION_COOKIE_NAME` | `ts_session` | Opaque session cookie name |
| `SESSION_TTL_HOURS` | `12` | Session lifetime |
| `SESSION_COOKIE_SECURE` | `false` | Must be `true` for production HTTPS |
| `PASSWORD_MIN_LENGTH` | `10` | Minimum accepted password length; request schema also sets a maximum |
| `CONSENT_POLICY_VERSION` | `2026-11-13` | Changing the notice version requires users to review consent again |
| `SESSION_RETENTION_DAYS` | `30` | Age threshold used by the explicit maintenance purge command for ended sessions |
| `AUDIT_RETENTION_DAYS` | `365` | Age threshold used by the explicit maintenance purge command for audit rows |

Retention cleanup is not a hosted scheduler in this repository; it runs only when an operator invokes the maintenance command. Resume and saved AI records remain until user deletion or account deletion.

## Request and processing limits

| Variable | Default | Notes |
|---|---:|---|
| `MAX_UPLOAD_MB` | `5` | Per-PDF upload size bound |
| `MAX_PDF_PAGES` | `10` | Accepted PDF page-count bound |
| `MAX_OCR_PAGES` | `5` | Maximum pages sent through OCR |
| `OCR_TIME_BUDGET_SECONDS` | `60` | Stop starting additional OCR pages after this budget |
| `MAX_JSON_BODY_BYTES` | `1048576` | JSON request body limit |
| `MAX_RESUME_TEXT_CHARS` | `100000` | Resume text limit for text-based endpoints |
| `MAX_BATCH_FILES` | `20` | Candidate PDFs accepted in one recruiter batch upload |
| `MAX_JOB_CANDIDATES` | `200` | Stored screening candidates per job |
| `MAX_COMPARE_CANDIDATES` | `4` | Maximum candidate comparison size |
| `DEFAULT_JOB_MATCH_COUNT` | `5` | Number of sample-job matches requested by default |

These are application-side bounds. A production reverse proxy should also impose a request-body limit, especially for chunked uploads.

## Rate limits

The limiters use in-memory counters per process. They are not shared across workers or machines.

| Variable | Default | Scope |
|---|---:|---|
| `RATE_LIMIT_REGISTER_PER_MINUTE` | `5` | Registration requests per client address |
| `RATE_LIMIT_LOGIN_PER_MINUTE` | `10` | Login requests per client address |
| `RATE_LIMIT_LOGIN_PER_ACCOUNT` | `20` | Login attempts per account over a 15-minute window |
| `RATE_LIMIT_UPLOAD_PER_MINUTE` | `20` | Upload requests per signed-in session |
| `RATE_LIMIT_ANALYSIS_PER_MINUTE` | `30` | Analysis requests per signed-in session |
| `RATE_LIMIT_AI_PER_MINUTE` | `10` | AI requests per signed-in session |

Use one API worker with the current in-memory limiter design. See [Deployment](DEPLOYMENT.md) and [Threat model](THREAT_MODEL.md).

## Retrieval and NLP

| Variable | Default | Notes |
|---|---|---|
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence-Transformer model; downloaded/cached on first semantic use if absent |
| `EMBEDDING_DIMENSION` | `384` | Expected embedding dimension for the configured model and index |
| `RETRIEVAL_BACKEND` | `faiss` | `faiss` for semantic index retrieval or `tfidf` for the supported keyword fallback |
| `FAISS_STARTUP_PROBE` | `true` | Probe native FAISS/Sentence-Transformer imports in a child process before use; a failed probe falls back to TF-IDF |

The fallback is reported as TF-IDF in analysis metadata; it should not be described as semantic retrieval. The index is built from the sample jobs dataset. Rebuilding it is an explicit maintenance task, not part of startup.

## Optional Gemini features

| Variable | Default | Required? | Notes |
|---|---|---:|---|
| `GEMINI_API_KEY` | Empty | No | Server-side key for consent-gated Resume Coach and Career Roadmap. Leave unset to disable provider calls |
| `GEMINI_MODEL` | `gemini-2.5-flash` | No | Configured provider model |
| `GEMINI_TIMEOUT_SECONDS` | `30` | No | Request timeout at the application boundary |
| `GEMINI_MAX_RETRIES` | `1` | No | Extra retry for transient failures; quota errors are not retried |
| `AI_DAILY_LIMIT_PER_USER` | `20` | No | Combined daily Coach/Roadmap request limit per user |

Gemini calls require network access and may consume provider quota. Live checks are opt-in, use synthetic inputs, and are separate from the default test suite. Never put the key in `frontend/.env`, source files, screenshots, terminal transcripts, or Git.

## Additional optional settings

The tables above include commonly overridden values. `Settings` also exposes `API_HOST`, `API_PORT`, `APP_NAME`, `APP_DESCRIPTION`, `APP_VERSION`, `EMBEDDING_DIMENSION`, `FAISS_INDEX_DIR`, `JOBS_DATASET_PATH`, `UPLOAD_DIR`, `LOG_DIR`, `LOG_FILE`, `LOG_MAX_BYTES`, `LOG_BACKUP_COUNT`, `SESSION_COOKIE_NAME`, `PASSWORD_MIN_LENGTH`, `RATE_LIMIT_REGISTER_PER_MINUTE`, `RATE_LIMIT_UPLOAD_PER_MINUTE`, `RATE_LIMIT_ANALYSIS_PER_MINUTE`, and `RATE_LIMIT_AI_PER_MINUTE`. Their defaults are shown in the corresponding sections and reflect `backend/core/config.py`.
