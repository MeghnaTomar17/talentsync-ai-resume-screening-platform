# Deployment (production configuration)

This repository is verified for **local** use (docs/LOCAL_SETUP.md). This page describes what a production deployment must configure. No production server was set up or tested as part of this project; everything below that depends on a specific host is marked as such.

## 1. Shape

```
Browser ──HTTPS──> reverse proxy (TLS, body-size limit, static files)
                     ├── https://app.example.org  → frontend/dist (static files from `npm run build`)
                     └── https://api.example.org  → uvicorn backend.main:app on 127.0.0.1:8000 (one worker)
                                                      ├── PostgreSQL (16 was used in recorded verification; confirm your selected production version; not internet-exposed)
                                                      └── STORAGE_DIR on a private disk (never served)
```

- Use **two subdomains of one site** (or one host with the API under a path). The session cookie is `SameSite=Lax`; the browser only sends it to the API when the app and the API are the same *site* (`app.example.org` and `api.example.org` are; `example.org` and `example-api.net` are not).
- Run **one uvicorn worker**. Rate limits and the AI-limit counters are kept in memory per process; several workers would each have their own counters (THREAT_MODEL.md §5).

## 2. Backend settings (`.env` on the server)

| Variable | Production value |
|---|---|
| `APP_ENV` | `production` — the API refuses to start if any of the next three rows is unsafe, and does not serve `/docs` |
| `SESSION_COOKIE_SECURE` | `true` |
| `CORS_ORIGINS` | `["https://app.example.org"]` (https only, no `*`) |
| `DATABASE_URL` | `postgresql+psycopg://talentsync:<long random password>@localhost:5432/talentsync` |
| `STORAGE_DIR` | an absolute path on a private, backed-up disk, e.g. `D:\talentsync\storage` |
| `GEMINI_API_KEY` | only if the AI Coach/Roadmap should be available |
| `LOG_DIR` | an absolute path; logs rotate at 1 MB × 5 files (`LOG_MAX_BYTES`, `LOG_BACKUP_COUNT`) |

Everything else has a safe default (see `.env.example`). Keep `.env` readable only by the service account.

Start command (from the repository root, venv active):

```powershell
alembic upgrade head
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1 --proxy-headers --forwarded-allow-ips 127.0.0.1
```

`--proxy-headers` makes the per-address rate limits use the real client address sent by the proxy. Only trust the proxy's own address.

## 3. Frontend build

```powershell
cd frontend
$env:VITE_API_BASE_URL = "https://api.example.org"
npm ci
npm run build          # output: frontend/dist
```

Serve `frontend/dist` as static files with a fallback to `index.html` for unknown paths (the app uses client-side routes such as `/app/jobs/…`).

## 4. Reverse proxy requirements

Whatever proxy is used (Caddy, nginx, IIS + ARR):

- TLS for both hosts; redirect HTTP to HTTPS.
- API host: request-body limit **110 MB** (one batch of 20 × 5 MB plus form overhead) and a read timeout of at least **300 s** (a batch is processed in one request). The API also rejects oversized bodies itself, but only when `Content-Length` is sent; the proxy limit covers chunked uploads.
- App host: send these headers on the static files:
  - `Content-Security-Policy: default-src 'self'; connect-src 'self' https://api.example.org; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'`
  - `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Strict-Transport-Security: max-age=31536000`
- Never serve `STORAGE_DIR`, `backups/`, `logs/` or the repository folder.

Example (Caddy 2, **not tested here**):

```
app.example.org {
    root * C:\talentsync\frontend\dist
    try_files {path} /index.html
    file_server
    header {
        Content-Security-Policy "default-src 'self'; connect-src 'self' https://api.example.org; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        X-Content-Type-Options nosniff
        Referrer-Policy no-referrer
        Strict-Transport-Security "max-age=31536000"
    }
}
api.example.org {
    request_body {
        max_size 110MB
    }
    reverse_proxy 127.0.0.1:8000 {
        transport http {
            read_timeout 300s
        }
    }
}
```

## 5. Database

- PostgreSQL listens on `localhost` only; the application user owns only the `talentsync` database (no superuser).
- Apply migrations with `alembic upgrade head` on every release before starting the API. `/ready` reports `not_migrated` if this was forgotten.
- Backups, restore and retention jobs: docs/OPERATIONS.md.

## 6. Release checklist

1. `git pull`, then `pip install -r requirements.txt` and `npm ci` (lockfiles are committed).
2. `alembic upgrade head`.
3. `python -m pytest tests -q` on the server's Python (or the same versions in CI).
4. Build the frontend with the production `VITE_API_BASE_URL`.
5. Restart the API; check `GET https://api.example.org/ready?check=true` shows `"status": "ready"` (or `degraded` if FAISS cannot load — keyword matching is used and labelled).
6. Sign in once as a candidate and a recruiter.

## 7. What stays environment-specific

Domain names and TLS certificates, the proxy software and its configuration, the service manager (Windows service / NSSM / systemd), PostgreSQL installation and tuning, disk encryption, off-site backup storage, log shipping and alerting. None of these were verified in this project.
