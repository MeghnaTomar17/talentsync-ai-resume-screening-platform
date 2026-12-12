# TalentSync AI — Workflow Testing Handbook

This handbook describes how to verify the application that exists in this repository: React/Vite frontend, FastAPI backend, PostgreSQL persistence, PDF parsing, deterministic resume/job scoring, optional consent-gated Gemini features, candidate workspace and recruiter screening workspace.

It is a test guide, not a claim that every planned feature exists. Record the commit, environment, test data, exact command, result, and any skipped checks when reporting a run.

## 1. Test safely

### Choose the right test environment

| Test type | Data store | Changes data? | Guidance |
|---|---|---:|---|
| Backend unit/API suite | Temporary SQLite by default | Isolated to test run | Safest starting point. `tests/conftest.py` builds the schema from Alembic migrations and uses temporary storage/logs. |
| Frontend unit suite | jsdom, mocked API | No application database | Safe to run independently. |
| Browser E2E journey (`frontend/e2e/journey.cjs`) | Running backend + migrated PostgreSQL | **Yes** | Uses committed synthetic fixture PDFs, creates accounts/jobs/analyses/screenings, and leaves some records. Use a dedicated disposable test database and storage directory only. |
| Browser accessibility audit (`frontend/e2e/a11y.cjs`) | Running backend + migrated PostgreSQL | **Yes** | Creates candidate/recruiter test data over the API. Use a dedicated test database and storage directory only. |
| Manual exploratory testing | Running backend + database | Usually | Use test-only accounts and synthetic resumes. Avoid deletion, password-change, purge, restore, or retention actions on real data. |

**Never set `TEST_DATABASE_URL` to the everyday `talentsync` database.** The backend test documentation explicitly says a PostgreSQL test database must be empty and that its data is deleted by the suite. Prefer the default temporary SQLite test mode unless PostgreSQL-specific behavior is the subject of the test.

For browser E2E, configure a separate database (for example, a distinct `talentsync_e2e` database), separate `STORAGE_DIR`, and development CORS origins. Confirm the effective database name and storage path before migrating or starting the API. Do not copy real resumes into E2E fixtures. The journey uses only the committed synthetic PDFs in `frontend/e2e/fixtures/`. The browser scripts are optional and their Playwright/axe packages are not in the normal frontend lockfile.

Do not run `backend.maintenance purge`, `check-storage --delete-orphans`, restore, account deletion, or database cleanup against a database containing personal or needed data. Do not enable live Gemini calls unless you intentionally want to send the documented minimized candidate data to Google.

### Required local tools and configuration

Use the versions and setup described in [LOCAL_SETUP.md](LOCAL_SETUP.md). The backend reads the root `.env`; the frontend reads `frontend/.env` and uses `VITE_API_BASE_URL` (default `http://localhost:8000`). Do not paste `.env` values into issue reports, screenshots, terminal transcripts, or this handbook.

Backend browser testing needs:

- Supported Python environment and installed `requirements.txt` packages.
- PostgreSQL reachable using the **test-only** `DATABASE_URL`.
- Latest Alembic schema applied to that test-only database.
- Private, disposable `STORAGE_DIR`.
- `APP_ENV=development` and explicit local CORS origins.
- Gemini may be left unconfigured; core resume and recruiter workflows should still work. Coach/Roadmap then show the appropriate configuration error after consent.

Frontend browser testing needs Node/npm dependencies from `frontend/package-lock.json` and the backend URL above. Optional Playwright E2E additionally needs Chromium and the packages listed at the top of each script.

### Start a local test stack

Run from the repository root in PowerShell. Use separate terminals. These commands start processes; the migration command changes **only the database selected by your test-only `DATABASE_URL`**:

```powershell
# Terminal A — repository root, virtual environment active
alembic current
alembic upgrade head
uvicorn backend.main:app --reload
```

```powershell
# Terminal B
Set-Location frontend
npm run dev
```

Visit `http://localhost:5173/` for the app, `http://localhost:8000/docs` for the development OpenAPI docs, and `http://localhost:8000/health` / `http://localhost:8000/ready?check=true` for operations checks.

Stop if the selected database/storage are not the test resources you intended. Do not infer that a successful import or `/health` means the database is ready; use `/ready?check=true`.

## 2. Verification layers and commands

Start with automated checks; then perform the end-to-end journeys below.

### Backend tests

From the repository root, with the project environment active:

```powershell
python -m pytest tests -q -rs --basetemp=./.pytest_tmp
```

Expected: pass with temporary SQLite unless the test output explicitly reports an optional test skipped. Gemini is mocked by the test fixtures; this does not verify a live Gemini key or provider availability. The real FAISS retrieval test may load/download the embedding model on first run. Review its skip reason instead of counting a skip as a pass.

Useful focused suites:

```powershell
python -m pytest tests/test_auth.py tests/test_persistence.py -q
python -m pytest tests/test_api.py tests/test_pipeline_reliability.py tests/test_pdf_parser.py -q
python -m pytest tests/test_candidate_product.py tests/test_recruiter.py -q
python -m pytest tests/test_ai_features.py tests/test_hardening.py -q
```

The PostgreSQL-only backup/restore test is skipped in SQLite mode. Do not switch to PostgreSQL for that test until `TEST_DATABASE_URL` is confirmed to reference an empty, disposable database: the documented suite deletes its data.

### Frontend tests and build

From `frontend/`:

```powershell
npm run lint
npm test -- --run
npm run build
```

Expected: Oxlint exits cleanly; Vitest/Testing Library reports all tests passed; `npm run build` completes both TypeScript project checks and Vite production bundling. A successful build does not verify API/database behavior.

### Skill extraction evaluation

From the repository root:

```powershell
python tests\evaluate_skill_extraction.py --markdown
python tests\evaluate_skill_extraction.py --split validation --details
```

This is an evaluation set, not a substitute for end-to-end parsing. Labels are documented as draft/unreviewed. Do not tune against the held-out `test` split.

### Browser E2E journey

The E2E script is `frontend/e2e/journey.cjs`. It tests a broad candidate and recruiter workflow, uses synthetic PDFs, and **writes records to the configured backend database**. Read the environment-safety section first.

From `frontend/`, with the isolated test stack running:

```powershell
npm install --no-save --package-lock=false playwright@1.52.0
npx playwright install chromium
node e2e/journey.cjs
```

Optional environment variables: `E2E_BASE_URL` (defaults to `http://localhost:5173`), `E2E_OUT` (defaults to the system temp directory). The script uses `sample_resume/sample.pdf` as a retry fixture in addition to the synthetic fixture PDFs; verify that file is synthetic and authorized for testing before running the journey. It reports each assertion and exits at the first failure. It creates uniquely named accounts and jobs; do not expect it to clean every created record.

### Browser accessibility and keyboard audit

The axe-based audit is `frontend/e2e/a11y.cjs`. It also creates test accounts/data through the API and therefore requires an isolated database/storage directory.

From `frontend/`:

```powershell
npm install --no-save --package-lock=false playwright@1.52.0 axe-core@4.10.3
npx playwright install chromium
node e2e/a11y.cjs
```

Expected checks include WCAG 2.0/2.1 A/AA axe rules, one `<h1>` and `<main>` per page, skip-link focus behavior, visible keyboard focus, dark theme, and 390 px layouts. This automated audit is not a human screen-reader evaluation.

### Reproducible Linux browser run

The following uses a disposable PostgreSQL 16.15 container and fresh private directories. Run from the repository root in Bash on a Linux host with Docker, the project Python dependencies, Node/npm, and Chromium system libraries available. Use separate terminals for database/backend and frontend/browser. All records are synthetic test records; remove the container and temporary directories after the run. Do not point these variables at any everyday database or storage path.

```bash
docker run --rm --detach --name talentsync-e2e-db \
  -e POSTGRES_DB=talentsync_e2e \
  -e POSTGRES_USER=talentsync_e2e \
  -e POSTGRES_PASSWORD=temporary-e2e-only \
  -p 55432:5432 postgres:16.15
export APP_ENV=development
export DATABASE_URL='postgresql+psycopg://talentsync_e2e:temporary-e2e-only@127.0.0.1:55432/talentsync_e2e'
export STORAGE_DIR="$(mktemp -d)"
export UPLOAD_DIR="$(mktemp -d)"
export LOG_DIR="$(mktemp -d)"
alembic upgrade head
uvicorn backend.main:app
```

In a second terminal, from `frontend/`, install the pinned optional browser tooling without changing package manifests, then start Vite:

```bash
npm ci
export E2E_TOOLS="$(mktemp -d)"
printf '{"private":true}\n' > "$E2E_TOOLS/package.json"
npm install --prefix "$E2E_TOOLS" --no-save --package-lock=false playwright@1.52.0 axe-core@4.10.3
export NODE_PATH="$E2E_TOOLS/node_modules"
"$E2E_TOOLS/node_modules/.bin/playwright" install chromium
export VITE_API_BASE_URL=http://localhost:8000
npm run dev -- --host 127.0.0.1
```

In a third terminal, from `frontend/`, run `node e2e/journey.cjs` and `node e2e/a11y.cjs`; both print individual checks and exit nonzero on failure. Save the full stdout and final summary with the commit and environment details. Automated CI runs these in the separate [Browser E2E and accessibility workflow](../.github/workflows/browser-e2e.yml), which provisions disposable PostgreSQL and temporary storage and uploads logs/screenshots. The scripts were not executed in the current Windows environment; the workflow run is the first confirmation of these browser results.

## 3. Startup and operational smoke checks

1. Start the API with the documented command, `uvicorn backend.main:app --reload`.
2. Confirm it remains running and reports no traceback or startup exception.
3. `GET /health`: expect HTTP 200 and `data.status = alive`. This is liveness only.
4. `GET /ready?check=true`: inspect every check. Expect database `ok` and a current Alembic revision. Retrieval can be degraded when TF-IDF is active or text cleaning lacks NLTK data; Gemini `not_configured` is acceptable when optional AI is intentionally disabled. A database not connected or not migrated means the application is not ready.
5. `GET /docs`: available in development; it is intentionally hidden in production.
6. Open the frontend; confirm the landing page appears and browser console has no unexpected errors. A landing-page render alone does not prove API connectivity.
7. Confirm the frontend points at the intended backend (`VITE_API_BASE_URL`) and the backend allows the frontend origin (`CORS_ORIGINS`).

## 4. Public and authentication workflows

Use test email addresses controlled for this test and a unique suffix per run. Avoid using personal production credentials.

### Landing and public navigation

- Load `/`; inspect the navigation, hero, workflow, feature sections, primary CTA, and footer.
- Activate navigation links and the primary CTA; verify they lead to the intended section or `/app/upload` (which should then require sign-in).
- Test keyboard navigation, visible focus, reduced-motion preference, and narrow viewport. Confirm there is no horizontal overflow.

### Candidate account

1. Open `/auth/register`; choose Candidate.
2. Register with a valid display name, unique email, and password satisfying the displayed/backend policy (10–128 chars; must not contain the email name and must not be highly repetitive).
3. Expect registration success, session creation, candidate navigation, and candidate workspace.
4. Sign out using the profile menu. Sign back in at `/auth/login`; verify correct destination and persisted role.
5. Negative checks: invalid email, too-short/weak password, existing email, incorrect password, and empty fields. Expect useful validation without raw traceback or password echo. Use a small number of login attempts; rate limits are real and per-process/per-account.

### Recruiter account and role guards

1. Register a separate account, choose Recruiter, and optionally enter an organization.
2. Verify recruiter navigation shows Jobs & Screening and recruiter-specific overview.
3. While signed in as recruiter, open a candidate-only route such as `/app/resumes`; expect an unavailable/role error rather than candidate data.
4. Sign in as candidate and open `/app/jobs`; expect the recruiter route to be blocked.
5. Repeat the checks through API/OpenAPI if testing authorization. Server-side checks are authoritative; hiding a link is not sufficient.

### Session and account security

- Test logout and verify protected routes redirect to login; an old session must not regain access.
- In a disposable account only, test logout-all and password change. Password change requires the current password and a valid new password, and revokes other sessions.
- Inspect the browser cookie by attributes only: session cookie should be HttpOnly and SameSite=Lax; do not copy its value into reports.
- Verify an unknown email and wrong password have the same public error message.
- Registration/login/logout state-changing requests should work through the UI's CSRF header behavior. API calls that omit `X-Requested-With: XMLHttpRequest` should fail with the documented CSRF error.

### Forgot-password page

Open `/auth/forgot-password`. Confirm that it clearly says email reset is not available and offers a path back to sign-in. This is an honest placeholder, not a password-reset workflow.

## 5. Candidate workspace test plan

Create a candidate account and use only synthetic or intentionally disposable test resumes. Candidate pages require a saved analysis for meaningful downstream checks.

### Dashboard (`/app`)

- Check the welcome state, summary metrics, recent activity, and action links with no data.
- Upload and analyze a resume; return to the dashboard and verify counts/activity reflect persisted data rather than invented values.
- Reload and verify the same account data persists.

### Resume upload and analysis (`/app/upload`)

1. Upload a valid synthetic PDF and enter a target job title/description if offered.
2. Verify validation, selected filename, actual upload/processing feedback, and successful navigation to the saved analysis.
3. Inspect extracted text/skills and evidence, parsing metadata/warnings, ATS score range (0–100), score breakdown, matched/missing/partial skills, score explanation, retrieval method, scoring version, and sample-job/source notes.
4. Run once with a supplied job description, then without one; the response should identify whether the source is user-provided or the sample dataset.
5. Negative fixtures: `notes.pdf` (not actually a PDF), `blank-scan.pdf` (no readable text/failed extraction depending on OCR availability), empty file, corrupted/encrypted PDFs if available, and a PDF beyond configured size/page limits. Expect the documented validation state and no half-saved resume/analysis.
6. Check upload processing does not claim backend stages completed unless the server actually reports them. Verify the API response, not just the animation.

### Resume library and versions (`/app/resumes`)

- Verify empty state, then confirm the uploaded resume appears with its latest version metadata.
- Open version details and inspect extracted text and parser metadata.
- Download the original file; confirm it is an attachment and matches the test fixture.
- Rename the display name and verify it persists after reload.
- Upload a new version; confirm version number increments and prior version remains accessible.
- Start an analysis from a selected saved resume version and verify that the analysis records the selected version.
- Delete only this disposable test resume; verify its versions/files and associated analyses disappear. Do not test this against a real resume.

### Saved analysis and score detail (`/app/analysis` or `/app/analysis/{id}`)

- Verify direct link, selected-analysis behavior, and reload persistence.
- Check skill evidence references the resume, confidence is described as heuristic, quality warnings are visible, and score components sum consistently with the documented weights (semantic 0.4, skill overlap 0.3, resume quality 0.3; bounded 0–100).
- Verify missing/non-finite score components are safely bounded (covered in unit tests).
- Compare an older/newer analysis for the same job/version; verify score deltas, skills added/removed, comparability warnings, and ordering. Compare different jobs/scoring versions and confirm the UI identifies that the comparison is not directly comparable.
- Delete one disposable analysis and verify history reflects removal.

### Analysis history (`/app/history`)

- Confirm newest-first summaries, resume/job labels, scores, and empty state.
- Filter/select analyses and compare exactly two. Verify invalid selection counts, route to comparison, and history returns correctly.
- Verify analyses from another candidate cannot be opened by URL or API (other user's IDs should return 404).

### Job matches (`/app/job-matches`)

- Select an analysis; verify the UI explicitly calls dataset matches sample records, **not live vacancies**.
- Sort by similarity and skills matched; verify ordering changes deterministically.
- Inspect match explanation, matched and missing skills, and expandable description excerpt.
- Check TF-IDF notice if that analysis used fallback retrieval.
- Follow the skill-gap and specific-job analysis links. Do not expect an Apply button or real vacancy feed; those are not implemented.

### Skill gaps (`/app/skill-gaps`)

- Choose an analysis; check required/matched, partial/related, and missing skill groupings and linked resume/job context.
- Verify the page explains that partial-skill relations are limited and do not alter the ATS score.
- Try no-analysis state and switch analyses; ensure old data is not displayed for the new selection.

### Resume Coach (`/app/coach`) — consent-gated Gemini

1. Select an analysis and inspect the purpose-specific consent notice before granting anything.
2. Confirm consent is unchecked initially and there is no `/ai/resume_feedback` request before the user grants consent and presses Generate.
3. Grant only this purpose; generate feedback. With a configured test Gemini key, inspect structured sections, suggestions, evidence quotations/verified flags, missing evidence, uncertainties, model and timestamp. With no key, expect a clear `ai_not_configured` error and no application crash.
4. Edit a suggestion, copy it, dismiss it, and undo dismissal. Confirm these edits are local UI state; they do not rewrite the source resume or ATS score.
5. Withdraw this purpose's consent in Account & Privacy; revisit Coach and verify another request is blocked until consent is granted again.

For a real provider call, use only a test account and a resume you have permission to send. The documented payload minimizes resume text and strips direct contact details/links, but still sends resume-derived data to Google. Check `docs/SECURITY_PRIVACY.md` before enabling it.

### Career Roadmap (`/app/roadmap`) — separate consent

- Select an analysis and verify roadmap consent is distinct from Coach consent and unchecked by default.
- Without consent, confirm inputs/generation are gated and no `/ai/career_roadmap` request is sent.
- With consent, try target role, beginner/intermediate/advanced, optional goals (including empty and max-length boundary), and Generate.
- With a live provider, verify structured ordered steps, rationale, learning sequence, practice activity, effort estimate, completion criteria, already-in-resume marker and notes. Tick/untick completion checkboxes and reload to confirm the UI labels completion as not saved.
- Confirm generated resources are not presented as verified links (backend strips links). Test no-key, timeout, invalid output and daily limit through mocked automated tests rather than repeatedly calling Gemini.

### Account & Privacy (`/app/account`)

- Update display name and candidate target role; verify persistence and reject fields not allowed for the current role.
- Change password only on a throwaway test account; verify wrong current password fails and other sessions are revoked.
- Download account data export; verify it belongs to the signed-in test account and includes the documented candidate data. Treat the exported resume text as sensitive and delete the export after inspection.
- Grant and withdraw each Gemini purpose independently; review consent history, policy version, data sent/not sent, and renewal state.
- Account deletion is irreversible for that account's stored records/files; test only on a disposable account after confirming the selected test environment.

## 6. Recruiter workspace test plan

Use a separate recruiter account. The recruiter screening files are private copies owned by that recruiter; they are not connected to candidates' accounts.

### Recruiter overview and jobs

- Open `/app`; verify recruiter metrics/recent jobs/screening batches reflect real rows and empty state is clear.
- Open `/app/jobs`; filter draft/open/paused/closed and check candidate/parsed/failed/stale counts.
- Create a job at `/app/jobs/new`: title and description, parse/suggest requirements, inspect extracted required/preferred skills, responsibilities, experience range/evidence, education, location/work mode/role level, then edit suggestions before saving.
- Add/remove skills; move a skill between required and preferred; verify the same skill cannot remain in both groups.
- Save as draft and as open. Verify title/description/requirements validation, detail page, edit path, status changes, and list counts.
- Change scoring-relevant requirements after screening; confirm previous candidate scores are visibly stale. Use Re-score and confirm they update against current requirements.
- Pause/close a job. Closed jobs should reject new screening and disallow edits where documented; reopening/status transitions should update the list/detail state.
- Delete only a disposable test job; verify its candidates/files are also removed.

### Batch screening and ranking

1. Open an open job detail page and select synthetic files from `frontend/e2e/fixtures/`: `asha-rao.pdf`, `ben-kumar.pdf`, `chen-li.pdf`, `blank-scan.pdf`, and `notes.pdf`.
2. Submit the batch. Verify every file receives an explicit parsed/failed/duplicate status; a bad file must not hide successful siblings.
3. Check parsed candidates have extracted skills, extraction metadata, scoring explanation, rank and current/stale state. Failed items should show stable error reason; retry a failed row with a valid replacement PDF and verify it becomes parsed.
4. Upload a duplicate in a separate small batch and verify duplicate handling. Do not exceed configured 20 files per request or 200 stored candidates per job during manual testing.
5. Check ranking order, score tie-break notes, keyword/skill filters, failed rows, and stable ordering after reload.
6. Change a required skill or job description; confirm stale score indication and run Re-score. Preferred skills may appear in coverage but must not change the score.

### Candidate detail and side-by-side comparison

- Open a ranked candidate; verify parsed resume text, extracted skills/evidence, matched/missing/partial requirements, score explanation and metadata.
- Select two candidates and compare. Verify required and preferred skill coverage statuses (matched/partial/missing), score values, and warnings for stale/mixed scoring versions.
- Test selecting fewer than 2, more than 4, failed/unparsed, or cross-job candidates; the UI/API should prevent or clearly report invalid comparisons.
- Sign in as another recruiter and try the first recruiter's job/candidate URL. Expect not-found/denied without revealing its contents.

### Analytics, exports, and screening history

- Open the job Analytics tab after screening. Check totals, score distribution, average/median, required-skill coverage, common matched/missing skills, failure reasons, and sample-size caveat. Empty-job values should be sensible (average/median may be null).
- Export CSV. Confirm it downloads, has one candidate per row and documented context columns, and excludes resume text. Automated tests cover CSV formula neutralization; use test values only if exercising spreadsheet injection handling manually.
- Open `/app/screenings`; confirm recent batches, per-file statuses and job context. Navigate from a batch to its job/candidate when links are available.

## 7. API, validation, privacy, and hardening checks

The canonical request/response formats and error codes are in [API.md](API.md). Use `/docs` or an API client only against the test stack.

- Response envelope: verify `success`, `message`, `data`, `error_code`, `timestamp`, `processing_time` consistently.
- Auth: unauthenticated private routes return 401; wrong role returns 403; another user's resources return 404. Check direct requests, not only React route guards.
- CSRF: state-changing requests without `X-Requested-With: XMLHttpRequest` return 403; UI requests include the required header.
- Upload validation: wrong signature, empty, oversized, corrupted, encrypted, no-page, too-many-page, blank/no-text PDFs; no successful resource should be persisted after a failed upload.
- Limits: 1 MB JSON default, 100,000 resume text chars, 20,000 job-description chars, 5 MB upload default, 10 page limit, OCR up to 5 pages, batch up to 20. Test boundary cases in automated tests or dedicated test data, not by stressing a live service.
- Security headers and request ID: verify `X-Request-ID`, no-store, nosniff, frame/referrer/content policies. Check response and matching metadata-only log; never log or report the request body, resume text, passwords, cookie values, API keys, prompts, or provider responses.
- Data isolation: candidate resume/analysis exports and recruiter job/candidate records must be account-scoped. Recruiters must not gain access to candidate-owned private resumes.
- Stateless compatibility routes: `/upload_resume`, `/analyze_resume`, `/rank_candidates`, legacy `/resume_feedback` and `/career_roadmap` have their own auth/role/consent behavior documented in API.md. The React app primarily uses saved-resource and `/ai/*` routes.
- Readiness: verify the app reports chosen retrieval mode and current DB revision. A TF-IDF fallback is a supported degraded state, not proof that FAISS ran. A live FAISS success should only be reported when the test directly confirms `retrieval_method=faiss`/readiness and the relevant test ran without skip.

## 8. Responsive, accessibility, and visual checks

Run the optional Playwright accessibility audit when its prerequisites are available, then manually inspect:

- Desktop around 1440×900, tablet around 768 px, and phone around 390×844.
- Every route fits viewport width; tables scroll within their wrapper instead of widening the document.
- Mobile menu opens/closes, Escape/route navigation behavior is correct, and collapsed desktop navigation retains accessible labels/tooltips.
- Keyboard-only: skip link is first Tab stop, focus moves to main, interactive controls have a visible focus indicator, menus can be used/dismissed, and password visibility is a button with an accessible changing label.
- Screen reader structure: one page-level H1 and appropriate main/nav landmarks; distinguish decorative imagery from informative logo alt text.
- Reduced-motion preference: transitions/animations become minimal and no information depends on animation.
- Contrast and text zoom: errors/statuses are not communicated by color alone; form errors are associated with the field or announced.

The automated axe suite is a useful gate, not a replacement for testing with an actual screen reader and keyboard on supported browsers.

## 9. Feature status — implemented vs not yet implemented

### Implemented and testable in this repository

- Candidate/recruiter registration, login, role authorization, cookie sessions, logout, logout-all and signed-in password change.
- Candidate PDF library, private resume versions/download, parsing metadata, skill extraction, saved analysis, ATS scoring/explanation, history and analysis comparison.
- Sample-dataset job matching with skills/reason explanations and skill-gap views.
- Recruiter job lifecycle, rules-based description suggestions, candidate PDF batch screening, per-file failures/duplicates/retry, deterministic ranking, candidate comparison, analytics, CSV export and screening history.
- Purpose-specific Gemini consent, consent history/withdrawal, optional feedback and roadmap with schema/evidence checks and safe provider error states.
- Account/profile update and data export; request limits, security headers, storage checks, backup/restore and retention tooling (operator workflows, not ordinary user features).

### Explicitly absent or listed as planned/limited

| Feature or capability | Current repository status |
|---|---|
| Email verification | Not implemented; no mail delivery workflow. |
| Forgot-password email reset | Not implemented; `/auth/forgot-password` is an informational page. Signed-in password change exists. |
| Resume bullet rewriting | Listed as a planned enhancement; no rewrite workflow/API is present. Coach suggestions are editable/copyable, but do not rewrite or save a resume. |
| Interview preparation assistant | Listed as a planned enhancement; no interview practice workflow/API is present. |
| Multilingual resume analysis | Listed as planned; current extraction/vocabulary and supported evaluation are not a multilingual product workflow. |
| Live job-board integration, candidate applications, alerts, saved jobs | Job Matches is explicitly sample-dataset based, not a live vacancy feed. No application/alert/saved-job workflow appears in the current routes/API. |
| Background/asynchronous batch screening | Screening is processed within the upload request; configured limits are 20 files/request and 200 candidates/job. A job queue/background worker is not implemented. |
| Candidate experience/years extracted from resumes and scored | Not implemented; job-description experience suggestions exist, but resume experience is not scored. |
| Broad non-technical role coverage | Known limitation: job sample data is 15 technology roles and the skill vocabulary is technology-focused. |
| External vector database | Listed as a planned enhancement; current retrieval uses FAISS or TF-IDF fallback. |
| Production Docker/cloud deployment | Listed as future work; deployment documentation exists, but this does not mean deployment is implemented or performed. |
| Live Gemini provider verification | Not established by mocked tests; an opt-in manual test exists and requires an intentional live key/call. |
| Human screen-reader evaluation | Not recorded; automated axe and keyboard checks exist. |

Treat the bottom table as a feature-gap inventory, not a promise that every item is in scope. Confirm product priorities before scheduling new work.

## 10. Suggested acceptance record

For each release candidate, keep a run record with:

```text
Commit:
OS / Python / Node / npm / PostgreSQL:
Database target: isolated test DB name only (never include URL/password)
Storage target: isolated test folder
Backend pytest: pass/fail, counts, skips + reasons
Frontend lint / tests / build: pass/fail + counts
Skill extraction evaluation: command, split, result
E2E journey: pass/fail, check count, failures
Accessibility audit: pass/fail, violation count, routes/viewport
Gemini: mocked / unconfigured / live test (never include key or sensitive prompt data)
Readiness: status and non-sensitive check states
Manual cases skipped and why:
Known issues / approved feature gaps:
```

Do not label an unrun, skipped, mocked, or blocked workflow as verified.
