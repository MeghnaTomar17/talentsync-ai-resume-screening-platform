# Testing

## Backend (pytest)

Repository root, virtual environment active:

```powershell
python -m pytest tests -q
```

- Uses a temporary SQLite database built **from the Alembic migrations**, a temporary storage folder and temporary logs (`tests/conftest.py`). Every test starts with empty tables.
- PostgreSQL run: set `TEST_DATABASE_URL` to an empty, dedicated database (all its data is deleted), e.g. `postgresql+psycopg://talentsync:PASSWORD@localhost:5432/talentsync_test`.
- Gemini is always mocked; no network calls to Google are made by the suite.
- `test_api.py::test_integration_real_faiss_retrieval` uses the real FAISS index and downloads the embedding model on first run (needs internet once).

| File | Covers |
|---|---|
| `test_skill_extraction.py`, `test_skill_normalizer.py` | Extraction rules, regressions for every fixed false positive/negative, evidence/sections/versions, taxonomy consistency, labelled-set quality gate per split |
| `test_pdf_parser.py`, `test_pipeline_reliability.py` | Parser selection, OCR fallback, upload validation codes, blank/scanned/partial PDFs, FAISS crash probe fallback, index validation, readiness, score bounds, deterministic ranking, safe 422s, CORS |
| `test_api.py` | Analysis/ranking/feedback endpoints, PDF→API regression |
| `test_auth.py` | Registration, password hashing, sessions (expiry, revocation, all devices), enumeration, rate limit, CSRF header, roles |
| `test_persistence.py` | Resumes/versions/analyses persistence, immutability, cross-user isolation, deletion, transactions, consent enforcement, logs without resume content, migrations up/down, models = migrations |

## Skill-extraction evaluation

```powershell
python tests\evaluate_skill_extraction.py --markdown
python tests\evaluate_skill_extraction.py --split validation --details
```

Labels: `tests/data/skill_labels.json` (unreviewed drafts; see `docs/SKILL_EXTRACTION_EVALUATION.md`). Never tune rules against individual `test`-split errors.

## Frontend

`frontend` folder:

```powershell
npm ci
npm run lint      # oxlint
npm run build     # tsc type-check + vite build
```

There is no automated frontend unit-test suite yet (planned for Phase 4). A manual end-to-end journey script exists: `frontend/e2e/journey.cjs` (instructions in the file).

## Recorded results

See the latest entries in `docs/ENGINEERING_LOG.md` (each phase lists command, environment and pass/fail counts).
