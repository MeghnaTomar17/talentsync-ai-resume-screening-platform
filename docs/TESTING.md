# Testing

For step-by-step candidate, recruiter, consent, security, and browser workflows, see the [Workflow Testing Handbook](WORKFLOW_TESTING_HANDBOOK.md).

## Backend (pytest)

Repository root, virtual environment active:

```powershell
python -m pytest tests -q -rs --basetemp=./.pytest_tmp
```

- Uses a temporary SQLite database built **from the Alembic migrations**, a temporary storage folder and temporary logs (`tests/conftest.py`). Every test starts with empty tables.
- PostgreSQL run: set `TEST_DATABASE_URL` to an empty, dedicated database (all its data is deleted), e.g. `postgresql+psycopg://talentsync:PASSWORD@localhost:5432/talentsync_test`.
- Gemini is always mocked through the `fake_gemini` fixture (`tests/conftest.py`); no network calls to Google are made by the suite. Four opt-in live test cases across the two modules in `tests/manual` are skipped unless explicitly enabled.
- `test_api.py::test_integration_real_faiss_retrieval` uses the real FAISS index and downloads the embedding model on first run (needs internet once).

| File | Covers |
|---|---|
| `test_skill_extraction.py`, `test_skill_normalizer.py` | Extraction rules, regressions for every fixed false positive/negative, evidence/sections/versions, taxonomy consistency, labelled-set quality gate per split |
| `test_pdf_parser.py`, `test_pipeline_reliability.py` | Parser selection, OCR fallback, upload validation codes, blank/scanned/partial PDFs, FAISS crash probe fallback, index validation, readiness, score bounds, deterministic ranking, safe 422s, CORS |
| `test_api.py` | Analysis/ranking/feedback endpoints, PDF→API regression |
| `test_auth.py` | Registration, password hashing, sessions (expiry, revocation, all devices), enumeration, rate limit, CSRF header, roles |
| `test_persistence.py` | Resumes/versions/analyses persistence, immutability, cross-user isolation, deletion, transactions, consent enforcement, logs without resume content, migrations up/down and upgrade from 0001 with data, models = migrations |
| `test_candidate_product.py` | Profile, password change (other sessions revoked), data export, resume rename, analysis comparison, recommendation signals |
| `test_recruiter.py` | Job lifecycle and validation, JD parser, batch upload with mixed valid/invalid/duplicate files, preferred skills not scored, reproducible ranking = single-analysis formula, stale scores + re-score, retry, comparison, analytics, CSV safety, file deletion, recruiter isolation |
| `test_ai_features.py` | Provider never called without consent, withdrawal, notice-version renewal, data minimisation, structured output and evidence check, link stripping, provider errors/timeouts/retries, malformed output, not configured, daily limit, logs |
| `test_hardening.py` | Sign-in required on **every** route and role checks on every role-specific route (from the OpenAPI schema), security headers (also on early rejections), CORS on 413, body-size and text-length limits, production settings refused/accepted, per-account sign-in limit, rate-limiter pruning, OCR render-size cap and time budget, retention purge, storage orphans/missing files, request id in logs, backup → data loss → verified restore (PostgreSQL + `pg_dump` only; skipped on SQLite) |
| `manual/test_gemini_live.py` | Opt-in real Gemini call (skipped unless `RUN_GEMINI_LIVE=1` and `GEMINI_API_KEY`) |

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
npm test          # Vitest + Testing Library (jsdom), src/__tests__
npm run build     # tsc type-check + vite build
```

Unit tests cover the API client, protected routes and role navigation, history/comparison, account forms, consent panel and AI pages (no request before consent, unverified evidence, error states), job form validation, skill editor, candidate filtering, ranking table and comparison table.

Accessibility unit tests (`src/__tests__/accessibility.test.tsx`): progress bars, skip link, single `<h1>` on auth pages, account-menu name, page titles.

Accessibility audit: `frontend/e2e/a11y.cjs` runs axe-core (WCAG 2.0/2.1 A + AA) on every public, candidate and recruiter page (also dark theme and 390 px), checks one `<h1>` and one `<main>` per page, that the skip link is the first Tab stop and moves focus to the content, and that focused elements show a focus indicator. The scripts and browser packages are not part of the standard frontend test dependency set. Read the safety prerequisites at the top of each script; use an isolated database and storage directory. If installing optional packages for your own browser run, use `npm install --no-save --package-lock=false playwright axe-core` and `npx playwright install chromium`; do not commit generated dependency changes.

End-to-end: `frontend/e2e/journey.cjs` runs the candidate and recruiter journeys from spec 14.4 in Chromium against a running stack. It writes records to the configured database and leaves some created accounts/jobs; use only the dedicated test database and storage directory. The PDF fixtures under `frontend/e2e/fixtures` are synthetic. The script also uses `sample_resume/sample.pdf`; verify that this file is authorized for testing before running the journey.

## Backend load check

`python scripts\load_check.py` against a running API (docs/OPERATIONS.md §6).

## Dependency audit

```powershell
pip install pip-audit
pip-audit -r requirements.txt
cd frontend; npm audit
```

## Recorded results

The latest verified results are recorded in `docs/ENGINEERING_LOG.md`. Historical entries list the command, environment, and pass/skip counts for their dated run; they are not a promise that an unrun environment currently passes.

### Verified baselines and deployment-branch workflow

The strongest retained **exact-count and coverage baseline** is Linux CI run [48962789130](https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/runs/48962789130): backend 272 passed / 4 skipped / 0 failed / 0 errored (276 collected), line coverage 90.51%, branch coverage 76.67% in the preceding unchanged-backend coverage run; frontend 44 passed / 0 failed / 0 skipped, 46.94% line and 43.22% branch coverage. The four skips were explicitly opt-in real Gemini checks. This is a historical result, not a claim about the later deployment commit.

On 2026-12-14, deployment-branch standard CI [run 49123547697](https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/runs/49123547697) completed successfully in 4m46s, and browser E2E/accessibility [run 49123547698](https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/runs/49123547698) completed successfully in 4m51s. Their backend/frontend/browser report artifacts were present on the GitHub run pages. Exact counts and refreshed coverage values were not available in the local checkout or unauthenticated artifact view during the documentation update, so they are intentionally not inferred from the earlier run. The final workflow status is verified; those exact report figures remain to be copied from the artifacts while they are retained.

The owner separately ran all four live Gemini integration checks with synthetic content: 4 passed, 0 failed, 141.16 seconds, with five non-blocking SWIG deprecation warnings. This is a manual live-provider result; it is not part of normal CI and the provider was not invoked by this documentation work.
