# Engineering Log

Format used for historical implementation entries: Problem · Cause · Investigation · Solution · Why this solution · Files changed · Tests · Result.

## 2026-12-14 — Owner-reported cloud deployment and manual acceptance

The owner reports that TalentSync was deployed and manually tested on this date. The reported frontend/API domains, Azure VM, Vercel, Neon, Caddy/Let's Encrypt, Cloudflare DNS, CPU Sentence Transformers, FAISS, persistent Docker volumes, and configured `gemini-2.5-flash` are recorded in [DEPLOYMENT.md](DEPLOYMENT.md#deployed-environment-owner-reported). These are owner-provided deployment observations, not independent cloud-console verification. The reported Azure region text (“India South Central”) is preserved as supplied and needs confirmation against the canonical Azure portal region name.

**Owner-observed smoke checks (not benchmarks):** authenticated analysis measured 8.413 s cold and 0.579 s warm with identical scores; a synthetic image-only PDF used EasyOCR, extracted 80 words, took 7.4505 s for warm OCR and about 8.098 s end-to-end, and surfaced partial-quality warnings; an API container restart preserved the session and resume database/file record, and original/downloaded PDF SHA-256 values matched; a live synthetic Gemini SDK response took 1.34 s. The container was observed at about 1.4 GiB RAM after OCR, with about 2.1 GiB host memory available and 8.5 GiB disk remaining. These are individual/point-in-time observations, not peak resource, latency-distribution, uptime, or capacity evidence.

All eight owner-reported manual browser workflows passed: candidate registration/login; resume upload and ATS analysis; recommendations and skill gaps; Resume Coach; Career Roadmap; saved AI result after refresh; recruiter job creation and batch screening; candidate comparison and CSV export. The owner reports synthetic accounts and temporary credentials were removed. Manual acceptance checks are not automated test cases or evidence of real-user adoption.

**Workflow status for deployment commit `8d33ec381b01e196b68c001fffe5acb451356993`:** [standard CI run 49123547697](https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/runs/49123547697) passed in 4m46s; [browser E2E/accessibility run 49123547698](https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/runs/49123547698) passed in 4m51s. Reports were uploaded, but exact test and refreshed coverage counts were not available in the local checkout/unauthenticated artifact view during this documentation update. Do not infer them. The last exact-count Linux baseline is [run 48962789130](https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/runs/48962789130): 272 backend passed, 4 opt-in Gemini skips, 44 frontend passed; 90.51% backend line / 76.67% branch (unchanged backend), 46.94% frontend line / 43.22% branch; NLTK, PostgreSQL backup/restore, lint and production build passed. The last exact browser baseline [run 48962789145](https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/runs/48962789145) recorded 46 journey checkpoints and 68 checks across 28 views with zero axe violations.

No live deployment was contacted, no account or database was accessed, no Gemini request was issued, and no tests or benchmark were run during this documentation update. No deployment was performed as part of the documentation work.

## 2026-12-11 — Linux CI validation baseline

**Evidence retained**

GitHub Actions run [48819062152](https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/runs/48819062152), commit `89c7e072e45e79ff21f48b5bfbadd80ca0601e29` (`fix(ci): correct runner context in coverage configuration`), ran on Ubuntu 24.04 with Python 3.12, Node.js 22, and PostgreSQL 16.15. Backend JUnit reported 276 collected cases: 271 passed, 5 skipped, 0 failed, 0 errored. Frontend Vitest reported 36 passed and 0 failed. Backend coverage was 90.61% lines and 77.05% branches; frontend coverage was 35.54% lines and 32.35% branches. The backend job used the disposable `talentsync_test` PostgreSQL service and its integration/backup-restore validation passed. Total workflow duration was 4m46s.

The five backend skips were four opt-in live Gemini checks (provider tests require `RUN_GEMINI_LIVE=1` and `GEMINI_API_KEY`) and `tests/test_pipeline_reliability.py::test_shipped_index_was_built_with_the_current_text_cleaning`, which reported missing NLTK stopwords/WordNet corpora. These are test execution outcomes, not model-quality metrics. The run's downloadable artifacts expire December 25, 2026; this log preserves the compact result after artifact expiry. Detailed coverage HTML and generated reports are not committed.

**Follow-up diagnosis**

The first Step 5 Linux run showed that both CI jobs' `nltk.download()` loops returned without an exception, but `nltk.data.find("corpora/wordnet")` then raised `LookupError`; the standard backend suite and all browser steps were therefore not reached. The pinned NLTK 3.10.4 downloader leaves packages that its index marks zipped (including WordNet) archived unless extraction is explicitly requested, as described in the [NLTK 3.10.4 release notes](https://github.com/nltk/nltk/releases/tag/v3.10.4). Both workflows now use `python -m nltk.downloader --extract` and then verify actual stopwords and WordNet reads; the standard CI also verifies `preprocessing.text_cleaner.cleaning_mode() == "nltk"`. The reliability test's skip condition remains unchanged. Run [48954661784](https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/runs/48954661784) confirmed the corpora load, production cleaning mode is `nltk`, and the previously skipped reliability test passes.

**Step 5 Linux validation**

The latest standard CI run [48954661784](https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/runs/48954661784), commit `4c563e20f7c90b8684c54bc488306dfb57cf1ceb`, ran on Ubuntu 24.04 / Python 3.12 / Node.js 22 with disposable PostgreSQL 16.15. Backend pytest reported 276 cases: 272 passed, 4 skipped, 0 failed, 0 errored; the four skips are the opt-in live Gemini checks. Backend coverage was 90.51% line / 76.67% branch. PostgreSQL backup/restore passed. Frontend Vitest reported 44 passed, 0 failed, 0 skipped; coverage was 46.94% line, 43.22% branch, 43.71% statements, and 34.80% functions. Frontend lint and production build passed. The backend reliability test using NLTK executed and passed. The frontend job took about 28 seconds; backend pytest took 65.58 seconds; the standard CI job ran about 4m36s from runner setup through cleanup.

The initial browser validation [48954661822](https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/runs/48954661822) used the disposable `talentsync_e2e` PostgreSQL service, isolated storage, and synthetic accounts/resumes. It stopped after 32 candidate journey checks while retrying a file that was already present in the batch. The later Step 6 investigation established this as a test-fixture defect: the retry fixture was a duplicate and the test waited for a parsed-success response that duplicates do not produce. The journey now uses a unique synthetic PDF and verifies the retry API response and updated ranking. The original axe/keyboard scan completed 68 checks across 28 pages with 23 axe violation occurrences affecting 30 nodes and 25 failed checks, including color contrast, focus visibility, and a nested Roadmap main landmark. These findings were remediated and revalidated in Step 6 below.

**Step 4 local validation**

Added eight React Testing Library/Vitest behavior tests: five candidate upload/recommendation/skill-gap/failure workflows and three recruiter batch-upload/retry/job-create workflows. Frontend coverage locally moved from the successful CI baseline of 35.54% lines / 32.35% branches (36 tests) to 46.94% lines / 43.16% branches (44 tests). The latter is a Windows local Vitest measurement; it must be confirmed on Linux CI. `npm run lint`, `npm run build`, both E2E JavaScript syntax checks, and `git diff --check` passed. The NLTK corpus test still reports its documented skip locally because corpora are absent and network downloads are unavailable here; no skip logic changed. Browser journey/axe checks were not run because this environment has no Docker engine or optional Playwright/axe installation. The journey now uses only a committed synthetic PDF; optional E2E dependencies are version-pinned in the reproducibility instructions. No generated coverage reports are committed.

## 2026-12-12 — Manual live Gemini validation

The project owner ran the four existing opt-in live Gemini tests manually using synthetic test content and securely entered credentials. Result: **4 passed, 0 failed, 141.16 seconds**. Five non-blocking SWIG deprecation warnings were emitted. Temporary credential environment variables were cleared afterward. No credentials or provider responses are retained here. This is a manual live-provider result, separate from Linux CI; Gemini remains disabled in normal CI.

## 2026-12-12 — Phase 1, Step 6: browser reliability and accessibility validation

**Retry journey diagnosis and correction**

The candidate/recruiter journey's retry step reused `asha-rao.pdf`, which had already been successfully screened in the same batch. Backend duplicate detection correctly returned a duplicate result; the test then waited for the parsed-success toast, so it timed out despite the retry endpoint working. The journey now clicks the visible retry control, uses a different committed synthetic resume (`diana-rossi.pdf`), observes the retry response, and checks the resulting candidate row/rank. The latest browser workflow passed all **46 scripted checkpoints**. This is the count of named journey checkpoints, not separate browser test cases or assertion count.

**Accessibility findings and fixes**

The original axe report identified contrast failures in sidebar-role labels, score pills, danger buttons, and selected tabs; the Roadmap page nested a second `<main>` inside the application layout; and focus rings were absent or not visible on several keyboard routes. Contrast colors were adjusted in the relevant existing styles, the Roadmap content landmark is now a `<div>` under the layout's single `<main>`, and shared input/landing focus styles were corrected. Landing workflow controls still failed one audit after those changes. Targeted diagnostics showed their `:focus-visible` rule matched and specified a 3px outline, while computed width remained 0px immediately after Tab. The controls had `transition: .3s`, which was interpolating the focus outline from zero. Restricting the transition to background color, border color, text color, and shadow fixed the race while preserving the workflow's state animation.

**Final Linux validation**

GitHub Actions run [48962789130](https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/runs/48962789130) at commit `661d97916d71aa29f5d49c596278d9aa8b06bfcc` completed on Ubuntu 24.04, Python 3.12.16, Node.js 22, and disposable PostgreSQL 16.15. Backend JUnit recorded 276 cases: **272 passed, 4 skipped, 0 failed, 0 errored**. The four skips were the opt-in live Gemini cases; their exact reason is `Set RUN_GEMINI_LIVE=1 and GEMINI_API_KEY to run the real Gemini check`. Live Gemini remained disabled in CI. NLTK stopwords and WordNet were prepared and runtime-verified; `preprocessing.text_cleaner` reported `Text cleaning mode: nltk`, and the shipped-index/text-cleaning reliability test executed as part of the passing backend suite. Backend line coverage calculates to **90.51%** from 3,857 statements and 366 missed statements in the coverage summary; branch coverage was **76.67%** in the preceding Linux run with unchanged backend code and tests. The latest coverage table prints a rounded combined `Cover` column of 88%; line coverage should be taken from statements, not that combined column. PostgreSQL integration, including the backup/restore round-trip test, passed as part of the full suite.

Frontend CI reported **44 passed, 0 failed, 0 skipped**. Coverage was 46.94% lines, 43.22% branches, 43.71% statements, and 34.80% functions. Frontend lint reported 0 warnings and 0 errors; the TypeScript/Vite production build passed. Locally, `npm run lint`, `npm run build`, `npm test -- --run` (44 passed across 8 files), `node --check e2e/a11y.cjs`, and `git diff --check` passed. These local checks are separate from Linux workflow results.

Browser E2E/accessibility workflow [48962789145](https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform/actions/runs/48962789145) completed successfully using an isolated temporary PostgreSQL service, fresh disposable accounts, isolated upload/storage paths, and synthetic PDF fixtures; no Gemini credentials or production data were used. The journey passed **46 checkpoints**. The axe/keyboard script reported **68 checks across 28 page views, 0 axe rule violations affecting 0 nodes, and 0 failed checks**; the focus sweeps covered Landing (15 stops), Sign in (8), Candidate dashboard (25), and Job detail (25). The 68 total combines axe, landmark/heading, skip-link, and keyboard checks, so it is not an independent test-case count. Automated axe success does not substitute for manual screen-reader review.

The standard CI backend job ran about 4m43s end-to-end (pytest itself 68.30s); frontend job about 25s; browser workflow job about 5m23s including runner setup and cleanup. Artifacts: backend/frontend test and coverage reports on run 48962789130; browser logs/screenshots on run 48962789145. GitHub Actions retention is 14 days (these artifacts are scheduled to expire December 26, 2026). The four live Gemini tests remain opt-in and were not rerun. No scoring, AI, retrieval, FAISS/NumPy, authentication, database architecture, or application dependency pin changes were made in Step 6.

---

## 2026-12-02 — Documentation and public repository presentation

**Scope**

Documentation and `.gitignore` only. Existing application source, tests, dependency manifests and lockfiles, migrations, runtime configuration, and application brand assets were not changed.

**Changes**

Reworked the root README around the current product and architecture; added a documentation index, configuration reference, and repository-local vector banner; replaced the frontend's Vite-template README with actual setup, commands, and structure; clarified local setup, browser-test prerequisites, synthetic fixture use, legacy Streamlit context, and historical report status. Added narrow ignore rules for local assistant/owner handoff files while retaining their local copies.

**Verification**

Relative Markdown file links resolve across the 24 public Markdown files; `git diff --check` is clean. All 157 protected application/config/test/migration/asset files match their pre-edit SHA-256 baseline. Frontend `npm run lint` passed, `npm test` passed (36 tests), and `npm run build` passed (Vite 8.4; main chunk 434.18 kB, gzip 139.87 kB). The full backend pytest run did not complete: during collection, importing FAISS from `tests/test_api.py:14` caused a Windows fatal exception (`0xc0000008`) and pytest reported 260 items collected with one collection error; SWIG deprecation warnings also appeared. A retry excluding that file was interrupted after stalling during collection, so no partial backend pass count is claimed. No database migrations, browser E2E flows, live Gemini calls, package installs, commits, or pushes were performed as part of the documentation work.

---

## 2026-09-30 — Skill extraction returned wrong and missing skills

**Problem**  
Uploaded resumes showed wrong skills (`R`, `C`, `TypeScript`, candidate names, city names) and missed obvious ones (C#, .NET, Node.js, FastAPI, PostgreSQL). Matched/missing skills and the skill-overlap part of the ATS score were therefore unreliable.

**Investigation**  
Traced every stage (raw PDF → extracted text → cleaned text → candidates → normalized → final) on two PDFs and four labelled synthetic resumes (`docs/SKILL_EXTRACTION_EVALUATION.md`). PDF extraction was *not* the cause — the raw text contained the skills. Baseline on the text the app actually used: **recall 5.4 %, precision 6.0 %**.

**Causes (several, stacked)**

1. The React upload page sent `cleaned_text` to `/analyze_resume`, and the backend extracted job skills from `cleaned_description`. `advanced_clean_text` lowercases and deletes every non-letter, so `C#` → `c`, `.NET` → `net`, `Node.js` → `node js`.
2. `normalize_skill` compared the input with the *alias keys* and returned the key, so `javascript` was returned instead of `JavaScript` (duplicates, un-canonical names).
3. `normalize_skill` then fell back to substring matching; with aliases like `c`, `r`, `ts`, `and`-containing words, `REST API` became `R` and random words became `C`, `TypeScript`, `Pandas`, `Weights & Biases`.
4. Pattern methods (bullets, capitalised words, version numbers) returned names, places, verbs and headings, and nothing filtered them.
5. `\b` word boundaries never match aliases ending in symbols (`c++`, `c#`, `.net`); `js` matched inside `node.js`.
6. Short/English-word aliases (`go`, `r`, `swift`, `spring`, `rest`) matched in ordinary prose and names.
7. Vocabulary gaps: HTML, CSS, .NET, Linux, Excel, Power BI… absent; Jest, Selenium, Flutter, Airflow… present in the categorizer but not in the alias map.

**Solution (smallest changes in the existing modules)**

| Change | File |
|---|---|
| Extract skills from the original text; keep FAISS retrieval and the quality report on cleaned text (as before) | `backend/main.py`, `frontend/src/pages/app/ResumeUploadPage.tsx` |
| Extract job skills from `job_description` instead of `cleaned_description` | `backend/main.py` |
| `normalize_skill`: canonical lookup returns the canonical name; substring fallback removed; `is_known_skill()` added | `preprocessing/skill_normalizer.py` |
| Controlled ambiguous-alias rules: `LIST_ONLY_ALIASES` (C, R, Go, Spring, Swift…) only inside lists; `CASE_SENSITIVE_ALIASES` (REST, Excel, Node…) only in exact case | `preprocessing/skill_normalizer.py`, `preprocessing/regex_skill_extractor.py` |
| Symbol-safe token boundaries; multi-word aliases also match hyphens/line breaks; canonical names are matched too | `preprocessing/regex_skill_extractor.py` |
| Pipeline keeps only vocabulary skills (LLM skills still kept when LLM is enabled); raw candidates still returned in `raw_skills` | `preprocessing/skill_extraction_pipeline.py` |
| Small vocabulary additions (~70 aliases) + categories for them, incl. a `Data Analysis & BI` category | `preprocessing/skill_normalizer.py`, `preprocessing/skill_categorizer.py` |
| `advanced_skill_extractor` now honours `enable_llm` | `preprocessing/skill_extractor.py` |
| Lazy imports: Gemini SDK only when LLM is enabled; EasyOCR only when OCR actually runs | `preprocessing/skill_extraction_pipeline.py`, `pdf_parser/ocr_parser.py` |

**Why this solution**  
Each cause was fixed in the component responsible for it; no new modules, frameworks, models or services. The deterministic, explainable design is kept — no LLM replacement. Precision was protected by the vocabulary filter and ambiguity rules instead of "extract more words".

**What is preserved**  
API routes and response schemas; ATS weights and formula; embedding model, FAISS index and retrieval input (still cleaned text); quality report input (still cleaned text); Streamlit app untouched.

**What it could affect**  
- ATS scores change: skill overlap now uses correct resume and job skills, and the quality report's skill-count penalty sees the real skill count.
- Unknown technologies not in the vocabulary are no longer shown (previously shown mixed with noise). They remain visible in `raw_skills`.
- Streamlit's local fallback still extracts from cleaned text (benefits from the extractor fixes but still loses C#/C++/.NET).

**Tests**  
New pytest suite `tests/` (42 tests): normalizer, extraction (symbols, prose sentences, false-positive traps, duplicates, empty input, no Gemini import), PDF parser failure cases, and a quality gate (recall and precision ≥ 95 % on the labelled set).

**Result**  
On the labelled set: **recall 5.4 % → 100 %, precision 6.0 % → 98.7 %**. One known false positive remains (company name *Oracle …* → Oracle Database).

---

## 2026-09-30 — Phase 1b: foundation hardening

| Problem | Cause | Solution | Files |
|---|---|---|---|
| `pip install -r requirements.txt` fails | Conflicting duplicate pins; `fastapi==0.115.0` needs `starlette<0.39` but `starlette==1.1.0` is pinned; `faiss-cpu` missing | Kept freeze versions, `fastapi==0.142.2` (`starlette>=0.46`), added `faiss-cpu==1.15.1`, `pytest==9.1.1`, `pywinpty` Windows-only marker. Verified with `uv pip compile` for Python 3.12 (Windows + Linux) | `requirements.txt` |
| Every upload ran EasyOCR | Pipeline always tried all parsers, OCR included | OCR only when best text-parser confidence < 50 (`OCR_FALLBACK_THRESHOLD`) | `pdf_parser/extraction_pipeline.py` |
| Resumes kept on disk | Deletion was commented out | Delete in `finally` after parsing; a failed delete is logged, not fatal | `backend/services/resume_service.py` |
| OCR flag ignored from React | Sent as form field, endpoint reads a query param | Send `?enable_ocr=true` | `frontend/src/services/resumeService.ts` |

Tests: `test_ocr_is_skipped_when_text_extraction_is_good`, `test_ocr_runs_as_fallback_when_text_parsers_fail`, `test_upload_parses_pdf_and_deletes_file`.

## 2026-09-30 — Phases 2–4, 7: JD matching, explainable score, partial skills

- **Problem:** the handoff's core flow (paste a JD → score) did not exist; the score had no breakdown; no partial/related skills.
- **Solution:**
  - `/analyze_resume` accepts optional `job_description` / `job_title`. Semantic score uses the same Sentence Transformer (`RetrievalService.score_job_description`, TF-IDF fallback like retrieval). Without a JD the old behaviour (best FAISS job) is unchanged. `job_source` tells which was used.
  - ATS weights moved to named constants (**same values 0.4/0.3/0.3**, see AUDIT D1). `utils/explainability.py` builds `score_breakdown` (score, weight, contribution per component) and plain-language `explanation` reasons — deterministic, no LLM.
  - `matching/skill_gap.py`: controlled related-skill groups → `partial_matches`. `missing_skills` keeps its old meaning (all unmatched job skills) so roadmap/coach consumers are unaffected; the score is unchanged.
  - Scoring logic shared by `/analyze_resume` and `/rank_candidates` through one helper (`_score_resume_against_job`) so both always agree.
- **Response schema:** additive only (`partial_matches`, `score_breakdown`, `explanation`, `job_source`); existing fields unchanged.
- **Tests:** `tests/test_ats_scoring.py`, `tests/test_api.py`.

## 2026-09-30 — Phases 5, 8, 9, 10: API hardening, coach inputs, candidate ranking

- `POST /rank_candidates`: 1–50 resumes vs one JD, sorted by ATS score, each with matched/missing/partial skills and reasons, plus a summary (average/highest/lowest, top candidate, most common gaps/matched skills).
- Empty resume/JD text → HTTP 400 (`InvalidInputError`). Gemini failures → HTTP 502 (`ExternalServiceError`) instead of "success" with an error text; the error marker is a constant shared by `utils/llm_feedback.py` / `utils/career_roadmap.py` and the services, so Streamlit still shows the same text.
- Coach receives `missing_skills` and the original resume text.
- `/health` checks FAISS files, jobs dataset and Gemini key (`degraded` when something is missing).
- FAISS index + metadata cached after the first load (was ~11 MB read per request).

## 2026-09-30 — Phase 6: frontend

- Upload page: optional job title + description.
- Analysis page: job source line, "Why this score?" card (component bars + reasons), partially covered skills.
- Coach page: sends original text + missing skills; shows backend error message.
- New Candidate Ranking page (`/app/ranking`, sidebar link): JD + multiple PDFs → ranked list with expandable reasons and gap summary.
- Axios interceptor shows backend `message` instead of "Request failed with status code …".
- Verified: `npm ci && npm run build` (tsc + vite) and `oxlint` pass (built in a scratch copy so `node_modules` never landed in the OneDrive folder).

## Verification (end-to-end, real FAISS + all-MiniLM-L6-v2)

- `python -m pytest tests -q` → **65 passed**.
- Upload `temp_resume.pdf` → analyze against a pasted .NET JD: 9 matched, 8 missing, 3 partial (Angular ← AngularJS, SQL Server ← SQL), ATS 67.45 with reasons.
- Rank IT-manager vs .NET resumes for that JD → .NET developer first (67.45 vs 45.45).
- No Gemini key → `/resume_feedback` returns 502 with a clear message; `/health` reports `degraded`.

## Suggested commits (once the project is in git)

Historical commit-message suggestions follow the repository conventions used at the time.

```text
docs: add CLAUDE.md, repository audit and engineering log
fix: extract skills from original text and repair skill normalization
test: add skill extraction evaluation set and regression tests
fix: make requirements installable and add faiss-cpu and pytest
perf: run OCR only as fallback and cache the FAISS index
fix: delete uploaded resumes after parsing
feat: score resumes against a provided job description
feat: add explainable ATS score breakdown and partial skill matches
feat: add candidate ranking endpoint with summary analytics
fix: pass missing skills to coach and report Gemini failures as errors
feat: add JD input, score explanation and candidate ranking pages
docs: update README and backend API docs
```

---

## 2026-11-12 — Phase 0: verified baseline audit (master specification)

**Problem**  
The new master specification (`TalentSync_Master_Product_Specification.md`) requires a verified baseline before any further change; earlier docs mixed verified and assumed status, and a Windows FAISS crash had blocked full runtime verification.

**Investigation**  
Read the full codebase against the spec; installed `requirements.txt` in a clean Python 3.12 Linux environment; ran the backend suite, the skill-extraction evaluation, live API probes (real/fake/blank PDF, empty text, 51-candidate batch, `enable_llm`, Gemini without key, foreign CORS origin), a FAISS index integrity check, and the frontend build and lint.

**Result**  
- `python -m pytest tests -q`: 65 passed, 0 failed, 0 skipped (Linux, Py 3.12). Labelled extraction set: 74 TP / 1 FP / 0 FN (reproduced).
- `npm run build` and `npm run lint`: pass (single 758 kB chunk warning).
- FAISS index is consistent (2,277 × 384, normalised, matches metadata and `jobs.csv`); no crash on Linux. Windows crash not reproducible here; diagnostic commands added to the audit. The TF-IDF fallback cannot catch a native crash because `faiss` is imported at backend start-up.
- Main gaps found: a real resume (`temp_resume.pdf`) is tracked in the public repo; failed/empty PDF parses return HTTP 200 success; Gemini is called without consent (Coach/Roadmap pages, `enable_llm`); 422 responses and logs echo request bodies; CORS reflects any origin with credentials; several verified skill false positives (Apache, Shell, Spring→Spring Boot, `ml`, Excel, Windows…).

**Files changed**  
`docs/BASELINE_AUDIT.md` (new), `docs/ENGINEERING_LOG.md` (this entry). No application code, tests, dependencies or configuration changed.

**Next**  
Phase 1 plan in `docs/BASELINE_AUDIT.md` §15, awaiting owner approval.

---

## 2026-11-12 — Phase 1: resume extraction reliability

**Problem**  
Phase 0 reproduced false positives from ambiguous words (Apache inside "Apache Spark", Shell/Oracle/Nest company names, transformers, flask, `5 ml`, "Excel at", Spring → Spring Boot, React from React Native), Go missed in prose, no evidence or version for extracted skills, Gemini extraction enabled by default in the convenience functions, the legacy Streamlit path extracting from cleaned text, and a real resume tracked in the public repository and used in evaluation.

**Cause**  
1. Ambiguous aliases had only two controls (list-only, case-sensitive); most were plain case-insensitive aliases.  
2. Pattern-based candidates (bullets, capitalised words, word + version) bypassed the ambiguity controls whenever the candidate happened to be a vocabulary word.  
3. No overlap handling, so a shorter alias inside a longer one produced a second skill.  
4. The alias "spring" was mapped to Spring Boot.  
5. `extract_skills()` defaulted to `enable_llm=True`.

**Investigation**  
Built a labelled set with dev/validation/test splits (37 resumes, unreviewed drafts) and measured the unchanged extractor first (baseline in `docs/SKILL_EXTRACTION_EVALUATION.md`). Rules were designed on dev, checked on validation, and the test split was measured at the end.

**Solution**  
- `preprocessing/regex_skill_extractor.py` rewritten around one function, `find_skill_mentions()`: unambiguous aliases + list-only + case-sensitive + new context-checked aliases, longest-match overlap resolution, evidence snippets, simple line-start section detection. `extract_skills_with_regex()` / `extract_skills_with_confidence()` keep their signatures.
- `preprocessing/skill_normalizer.py`: `CONTEXT_ALIASES`, `CONTEXT_ALLOWED_FOLLOWERS`, more list-only/case-sensitive aliases, new aliases, new canonical *Spring Framework*, `VOCABULARY_VERSION`.
- `preprocessing/skill_extraction_pipeline.py`: returns `skill_details`, `extractor_version`, `vocabulary_version`; LLM off by default; LLM suggestions limited to the vocabulary.
- API: `/analyze_resume` returns the new fields (additive); `enable_llm=true` is rejected with HTTP 400 on `/analyze_resume` and `/rank_candidates`.
- Streamlit (legacy, minimal): extracts from original text; Gemini only after an unchecked-by-default consent checkbox.
- `temp_resume.pdf` untracked (`git rm --cached`); it remains in Git history (removing it from history requires a force-push — owner decision).

**Why this solution**  
Precision first, explainable rules, no new libraries or models, no change to ATS weights, routes or the React flow. A rule is only added with a regression test.

**Files changed**  
`preprocessing/regex_skill_extractor.py`, `preprocessing/skill_normalizer.py`, `preprocessing/skill_categorizer.py`, `preprocessing/skill_extraction_pipeline.py`, `matching/skill_gap.py`, `backend/services/skill_service.py`, `backend/models.py`, `backend/main.py`, `app/streamlit_app.py`, `frontend/src/types/api.ts`, `tests/data/skill_labels.json` (new), `tests/evaluate_skill_extraction.py`, `tests/test_skill_extraction.py`, `tests/test_skill_normalizer.py`, `tests/test_api.py`, `tests/skill_extraction_cases.py` (removed; data moved to JSON), `temp_resume.pdf` (untracked), docs.

**Tests**  
`python -m pytest tests -q` → 110 passed (Linux, Python 3.12). Held-out test split: micro precision 98.7 %, recall 100 %, F1 99.3 % (17 resumes, unreviewed labels). `npm run build`, `npm run lint` pass.

**Result / limitations**  
See `docs/SKILL_EXTRACTION_EVALUATION.md` (v2). Remaining held-out error: "AWS Entry Level Welder" → AWS.

---

## 2026-11-12 — Phase 2: PDF and analysis pipeline reliability

**Problem**  
A text file renamed `.pdf` or a blank PDF returned HTTP 200 "Resume parsed successfully" with empty text; there was no size, page or signature check; OCR ran on garbage input; FAISS was imported when the API started, so a native FAISS/torch crash (seen on Windows) killed the whole API and the TF-IDF fallback never got a chance; `/health` reported FAISS "ready" because two files existed; responses did not say whether semantic or keyword matching ran; 422 responses and logs echoed full request bodies (resume text); CORS reflected any origin with credentials; ranking ties depended on input order.

**Solution**  
- `pdf_parser/pdf_inspector.py` (new): signature in the first 1,024 bytes, size limit, open-ability, encryption, page limit; per-page text-layer and two-column inspection.
- `backend/services/resume_service.py`: validation before parsing; generated file names; client filename no longer logged (SHA-256 prefix instead); `ExtractionError` (HTTP 422, `pdf_no_text`) when no text is extracted; structured metadata (page/word/character counts, pages without text, OCR used, warnings, recommendations, `extraction_status`, `quality_indicator`, `parser_version`); file deleted in `finally`.
- OCR limited to `MAX_OCR_PAGES`.
- Error envelope gains `error_code`; validation errors returned and logged without input values.
- `backend/services/retrieval_service.py`: FAISS imported lazily; a child-process probe imports FAISS + Sentence Transformers before first use and switches to TF-IDF if it crashes; index validated on load (metric, dimension 384, vectors = metadata rows); `RETRIEVAL_BACKEND=tfidf` switch; empty query returns no jobs; scores clamped 0–100; each job and analysis reports `retrieval_method` / `semantic_method`.
- `/health` is liveness only; new `/ready` reports checked dependency state (`?check=true` runs the probe and index validation).
- `backend/services/analysis_service.py` (new): the single analysis/ranking implementation used by every route; deterministic tie-break (ATS, skill overlap, semantic, candidate id); `scoring_version` (`ats-1.0`) in responses and breakdown; sample job data labelled (`source: sample_dataset`, `job_data_note`).
- `matching/ats_scorer.py`: weights unchanged; inputs that are missing/NaN/infinite count as 0; scores clamped; weights asserted to sum to 1.
- CORS: explicit origins from `CORS_ORIGINS`; startup refuses `*`.
- Frontend: shows limits, page/word counts, warnings and recommendations after upload; labels sample job data and TF-IDF fallback; `ApiError` carries `error_code`.

**Tests**  
`tests/test_pipeline_reliability.py` (new, 32 cases): every upload error code, blank and scanned PDFs, OCR failure, partial scans, temp-file cleanup on failure, TF-IDF mode, simulated FAISS crash (`os._exit(139)` in the probe), index/metadata mismatch, missing index, shipped index valid, readiness not "ready" before checks, NaN/inf scores, clamping, deterministic ties, versions and sample-data label, JD skills from original text, no resume text in 422 responses, CORS. Full suite: 142 passed. Live run (Linux, real FAISS): `/ready?check=true` → `ready` in 9.4 s (first call), analysis reports `retrieval_method=faiss`, logs contain no file names or resume text.

**Not verified**  
The FAISS probe on Windows (needs the owner's machine); OCR on a real scanned resume; parser time limits (not implemented — page limits only).

---

## 2026-11-12 — Phase 3: database foundation and authentication

**Problem**  
No accounts, no persistence (resume text and results lived in browser `sessionStorage`), UI-only sign-in, no ownership or role checks, no consent records, and the Coach/Roadmap pages sent resume data to Gemini as soon as they opened.

**Decisions**  
- ORM/migrations: SQLAlchemy 2.0 + Alembic (no ORM existed; these are the standard FastAPI pairing). Driver: psycopg 3 (binary wheels for Windows). PostgreSQL is the target; SQLite is used only by tests, built from the same migrations.
- Sessions: random token in an HttpOnly SameSite=Lax cookie, SHA-256 hash stored server-side (revocable, nothing in `localStorage`); CSRF defence via a required `X-Requested-With` header plus explicit CORS origins.
- Passwords: Argon2id via `argon2-cffi` (already a pinned dependency).
- Files: private local storage with generated keys (`backend/storage.py`), swappable later.
- Profile tables were not added: `display_name`/`organization` live on `users` (smallest schema that covers Phase 3; recruiter profile and job tables come with Phase 5).
- Consent was implemented and enforced server-side now (rather than in Phase 6) because persisting consent is a Phase 3 task and the old pages sent data without it; Phase 6 refines the AI features themselves.
- Existing stateless routes were kept for compatibility but now require sign-in (`/rank_candidates` recruiter only; `/resume_feedback` and `/career_roadmap` candidate + consent).

**Solution (files)**  
`backend/db/` (session, models), `migrations/` + `alembic.ini` (revision 0001), `backend/core/security.py`, `backend/auth.py`, `backend/storage.py`, `backend/container.py` (shared service instances), `backend/routers/{auth,resumes,analyses,consents}.py`, `backend/main.py` (routers, CSRF middleware, auth on legacy routes, database readiness), `backend/models.py` (API schemas), `backend/core/{config,exceptions}.py`, `requirements.txt` (SQLAlchemy 2.0.55, alembic 1.20.1, psycopg 3.3.6), `.env.example`, `.gitignore` (`storage/`).  
Frontend: cookie-based API client, `useAuth`, `RequireAuth` route guard, real sign-in/registration (role choice), password-reset page marked unavailable, role-based navigation, working mobile menu and profile menu with sign-out (inert notification button removed, hard-coded name removed), resume library (versions, extracted text, delete with confirmation), analysis history, analysis page loaded from the API (with skill evidence), consent panel, Coach/Roadmap on demand, Account & Privacy (consents, sign out everywhere, delete account). `store/resumeStore.ts` and `hooks/useAuthForm.ts` removed. Mutations are no longer retried automatically.

**Tests**  
- New: `tests/test_auth.py` (18 cases), `tests/test_persistence.py` (19 cases). Existing API tests now run as signed-in users.
- `python -m pytest tests -q` → **179 passed** on SQLite and **179 passed** on PostgreSQL 16 (`TEST_DATABASE_URL`), Linux, Python 3.12.
- Alembic on PostgreSQL 16: `upgrade head` → `downgrade base` → `upgrade head` succeeded; `test_models_match_the_migrations` confirms no drift.
- `npm run lint` (no findings), `npm run build` (tsc + vite) pass.
- Browser journey (Playwright, Chromium, real backend on PostgreSQL + Vite dev server; script `frontend/e2e/journey.cjs`): protected route redirects to sign-in → register candidate → upload `sample.pdf` → saved analysis opens and survives reload → history lists it → Coach shows consent, **0 AI requests before consent** → after consent one request (502 without a key, shown as an error) → consent withdrawn → resume deleted, history empty → 390 px width: no horizontal overflow, navigation opens → sign-out, protected page redirects → recruiter sees only Overview/Screening/Account and is blocked from candidate pages.

**Known limitations / not done**  
No password reset or email verification; rate limits are per process; no retention schedule; backup/restore not drilled; recruiter jobs/screening persistence (Phase 5); frontend unit tests (Phase 4); Streamlit legacy app cannot use the authenticated API and falls back to local processing; Windows setup not executed by us.

---

## 2026-11-13 — Phase 4: candidate product completion

**Already present (Phase 3)**  
Accounts, resume library with versions, saved immutable analyses, history, consent panel, Account & Privacy (consents, sign out everywhere, delete account).

**Gaps**  
No profile editing or password change; no way to compare analyses; no data export; versions other than the latest could not be analysed, downloaded or reviewed from the UI; job recommendations showed only a similarity number; no Job Matches / Skill Gaps pages; no frontend unit tests.

**Solution**  
- API: `PATCH /auth/me` (name; target role for candidates, organisation for recruiters), `POST /auth/password` (revokes other sessions), `GET /auth/me/export`, `PATCH /resumes/{id}`, `GET /analyses/compare`. Recommendations carry `matched_skills`, `missing_skills` and `match_explanation` computed with the same extractor and skill-gap logic as the score (`AnalysisService.recommendation_signals`). Scoring unchanged (`ats-1.0`).
- Migration `0002`: `users.target_role` (nullable).
- React: Job Matches, Skill Gaps and Compare pages; history selects two analyses; resume library lists every version (analyse, download PDF, view text) and renames; analyse a saved resume against a job; overview with a score trend (with a screen-reader table) and top gaps; profile, password and export cards; analysis page actions (delete, compare, job matches) and job-description context; score pie chart replaced by a bar chart with a text table (a pie implied the scores were parts of a whole).
- Frontend tests: Vitest + Testing Library + jsdom added (no test stack existed; this is the standard Vite pairing).

**Tests**  
`tests/test_candidate_product.py` (12). Full suite 191 passed (SQLite). Vitest 14 passed.

---

## 2026-11-13 — Phase 5: recruiter product completion

**Already present**  
Stateless `/rank_candidates` (≤ 50 texts, recruiter only) and a React page that parsed PDFs one by one and ranked them; nothing was saved.

**Decisions**  
- Tables `jobs`, `screening_batches`, `screening_candidates` (migration `0003`). Screening copies belong to the recruiter and are never linked to candidate accounts (spec 3.2).
- Same ATS formula as candidate analysis (`AnalysisService.score_for_job` → `score_against_job`); skill overlap uses the recruiter-confirmed **required** skills, falling back to skills detected in the description; preferred skills are reported but never scored, so required and preferred stay separate without changing the weights. One ordering function (`ranking_key`) for every ranking.
- Each file is processed in its own transaction; failures become visible `failed` rows (retryable), duplicates (same SHA-256 in the job) are reported and not stored. Batch processing stays synchronous (≤ 20 files per request): no measurement showed a need for background workers.
- Editing scoring-relevant job fields bumps `requirements_version`; old scores are marked stale and only change after an explicit re-score (no silent rewrites).
- JD parsing is rules-based (`preprocessing/jd_parser.py`): headings and "nice to have / a plus" lines decide required vs preferred; experience only when a number of years is stated; education only when a degree is named. Output is a suggestion the recruiter edits.
- The unsaved one-off ranking page was replaced by job-based screening (`/app/ranking` redirects to `/app/jobs`); the stateless API route is kept.

**Tests**  
`tests/test_recruiter.py` (24): lifecycle and validation, parser, mixed batch (valid, not-a-PDF, blank, duplicate), preferred not scored, ranking reproducible and equal to the single-analysis formula, stale + re-score, retry, limits, closed job, detail, comparison, analytics zero-vs-unavailable, CSV formula injection and no resume text, file deletion, recruiter-to-recruiter isolation on every route, account deletion, export. Full suite 215 passed. Vitest 23 passed.

---

## 2026-11-13 — Phase 6: Gemini consent and optional AI features

**Already present (Phase 3)**  
Purpose-specific consent records, server-side enforcement, withdrawal; Coach/Roadmap only on request.

**Gaps**  
Free-text Markdown output parsed with string heuristics; no timeout, retry or quota handling; provider errors surfaced through a magic text prefix; `genai.configure` at import time; resume sent with contact details; roadmap prompt asked for "resources" (risk of invented links); consent notice did not list exactly what is sent; no consent history; no usage cap.

**Solution**  
- `backend/services/gemini_client.py`: lazy SDK import, configurable model/timeout/retries, retries only for transient errors, JSON mode + Pydantic validation, stable error codes, metadata-only logging, `call_provider` seam for tests.
- Coach (`feedback_service.py`): contact details removed before sending (phone detection ignores date ranges), structured sections for the spec areas, prompt rules against invented facts and protected-trait inference, every quoted evidence string checked against the resume (`verified` flag).
- Roadmap (`roadmap_service.py`): no resume text; optional experience level and learning goals; links stripped; effort labelled as an estimate; target role defaults to the profile.
- Consent: notice lists data sent / not sent, `needs_review` after a notice change, `CONSENT_POLICY_VERSION` → `2026-11-13` (the notice text changed, so earlier grants must be renewed), `GET /consents/history`, per-user daily limit (`AI_DAILY_LIMIT_PER_USER`) counted from audit events, legacy routes use the same checks.
- React: consent panel with the data lists, editable/dismissable suggestions, verified/unverified evidence, roadmap form and steps, AI error states that say the analysis is unaffected; consent history in Account & Privacy.

**Tests**  
`tests/test_ai_features.py` (28) plus updated consent tests: provider not called without consent (feedback, roadmap, legacy routes), withdrawal blocks later calls, old-notice consent blocked, minimisation, roadmap without resume text, invalid model output rejected, timeout/quota/unavailable codes and retry counts, analysis unaffected by failures, not-configured makes no call, daily limit, no resume text/key in logs. `tests/manual/test_gemini_live.py` is opt-in and was **not run** (no key here): the real Gemini integration remains **unverified**.

---

## 2026-11-13 — Phases 4–6 verification

Environment: Linux, Python 3.13.18, PostgreSQL 16, Node 22.23.4, Chromium (Playwright).

| Command | Result |
|---|---|
| `python -m pytest tests -q` (SQLite) | 241 passed, 2 skipped (manual live Gemini tests) |
| `TEST_DATABASE_URL=postgresql+psycopg://…/talentsync_test python -m pytest tests -q` | 241 passed, 2 skipped |
| `alembic upgrade head` → `downgrade base` → `upgrade 0002` → `upgrade head` (PostgreSQL 16) | OK, head `0003` |
| `npm run lint` / `npm test` / `npm run build` | no findings / 30 passed / OK (single ~870 kB chunk warning, unchanged in kind) |
| `node e2e/journey.cjs` (uvicorn on PostgreSQL with real FAISS, `npm run dev`, no Gemini key) | 45 checks passed: candidate journey (profile, upload, analysis, reload, new version, re-analysis, comparison, job matches, skill gaps, coach 0 AI requests before consent → 1 after, error shown, withdrawal, history, 390 px on 5 pages, delete, sign-out) and recruiter journey (suggested requirements, move skill, create, 5-file batch with 2 failures, ranking, retry, filter, detail, comparison, analytics, CSV, other recruiter blocked, close, 390 px on 4 pages), no unexpected console errors |

Found and fixed during the browser run: at 390 px the workspace grid could grow wider than the screen (long breadcrumb / long button labels); the grid now uses `minmax(0, 1fr)` and buttons wrap on small screens.

**Not verified**  
Real Gemini calls; Windows setup and the FAISS probe on Windows; OCR on real scanned resumes; performance of large batches beyond 20 files per request.

---

## 2026-11-29 — Phase 7: security, accessibility and production hardening

Environment: Linux container, Python 3.12.3 (venv via uv), PostgreSQL 16, Node 22.23.5, Chromium (Playwright), 2 vCPU.

**Already present**
Argon2id passwords, hashed session tokens, CSRF header, explicit CORS, per-address/per-session rate limits, object-level authorization with 404s, upload validation, private storage, consent enforcement, logs without resume content.

**Gaps found in the review** (THREAT_MODEL.md lists every flow)
- No limit on request body size or on resume-text length in the JSON endpoints.
- No security headers; `/docs` always served; no protection against starting production with insecure settings.
- CORS was the innermost middleware: 403/413 answers had no CORS headers, so the browser could not read them.
- Sign-in limit only per address (guessing one account from many addresses was unlimited); the rate limiter never forgot keys.
- OCR rendered pages at their declared size (a PDF can declare ~5 m × 5 m pages) and had no time limit.
- No retention for ended sessions/audit events, no way to find orphaned files, no backup/restore procedure.
- 25 Python packages and Vite with published vulnerabilities.
- axe-core found contrast failures on almost every page (muted text 4.48:1 on the page background), no skip link, two `<h1>` on auth pages, progress bars without a role, focusable elements inside `aria-hidden` charts, an unnamed account button on phones, and blue-on-navy text in the dark theme (3.3:1).
- One 917 kB JavaScript bundle.

**Solution**
- `backend/main.py`: security-header middleware (outermost after CORS), body-size limit (JSON 1 MB, multipart one batch), CORS moved to the outside, `X-Request-ID` on every response and log line, docs hidden in production.
- `backend/core/config.py`: `APP_ENV`; `production_problems()` (insecure cookie, non-https/`*` origins, SQLite or placeholder DB password) — the API refuses to start in production with any of them.
- `backend/models.py`: maximum lengths on all client-supplied text and lists.
- `backend/routers/auth.py`, `backend/core/security.py`: per-account sign-in limit (20 per 15 min, also for unknown emails); limiter prunes stale keys.
- `pdf_parser/ocr_parser.py`: render ≤ 2000 px per page; `OCR_TIME_BUDGET_SECONDS`; warning when the budget stopped OCR.
- `backend/maintenance.py`: `purge`, `check-storage [--delete-orphans]`, `backup`, `restore --yes` (checksums, row counts, revision; password via `PGPASSWORD`; archive names validated as storage keys).
- `requirements.txt`: 25 upgrades (pypdf 6.21.4, starlette 1.3.1, python-multipart 0.0.31, cryptography 50, pillow 13, torch 2.13/torchvision 0.28, transformers 5.10.4, sentence-transformers 5.6, nltk 3.10.4, tornado 6.6.1, …); streamlit 1.66.1 (legacy UI, needed for pillow 13; still starts and renders); `torchaudio` removed (never imported; no release for torch 2.13). `npm audit fix` (Vite 8.4).
- Frontend: colour tokens meeting 4.5:1 (light and dark), skip link in every layout, `main#main-content`, decorative auth heading no longer an `<h1>`, `role="progressbar"` with values and names, `accessibilityLayer={false}` on hidden charts, account-menu name kept on phones, no button inside a link, page titles per route, workspace pages lazy-loaded.
- Docs: `THREAT_MODEL.md` (threats, mitigations, checklist, open risks), `DEPLOYMENT.md`, `OPERATIONS.md`; API, security, testing guides and `.env.example` updated.

**Backup/restore drill** (PostgreSQL 16, database with 3 users, 1 job, 5 screening candidates, 4 stored PDFs, 17 audit events)
1. `python -m backend.maintenance backup --out /tmp/bk` → `database.dump`, `storage.zip`, `manifest.json`.
2. API stopped; `DROP DATABASE talentsync; CREATE DATABASE talentsync OWNER talentsync;` and the storage folder deleted (simulated loss).
3. `restore … ` without `--yes` → exit 2, nothing changed.
4. `restore … --yes` → row counts and revision `0003` equal to the manifest, exit 0; `check-storage` → 0 missing, 0 orphans; `alembic current` → `0003 (head)`.
5. Repeated automatically by `test_backup_and_restore_round_trip` (PostgreSQL run): backup, delete a resume through the API, restore, resume readable again; tampered archive refused.

**Results**

| Command | Result |
|---|---|
| `python -m pytest tests -q` (SQLite) | 260 passed, 3 skipped (2 manual Gemini, 1 backup drill needs PostgreSQL) |
| `TEST_DATABASE_URL=postgresql+psycopg://…/talentsync_test python -m pytest tests -q` (pg_dump on PATH) | 261 passed, 2 skipped |
| `python tests/evaluate_skill_extraction.py` | unchanged: held-out test micro P 98.7 / R 100 / F1 99.3 |
| `pip-audit -r requirements.txt`; `pip-audit` (installed env) | No known vulnerabilities (torch CPU wheels not on PyPI, not audited) |
| `npm audit` | 0 vulnerabilities |
| `npm run lint` / `npm test` / `npm run build` | no findings / 34 passed / OK, main bundle 436 kB (140 kB gzip), was 917 kB |
| `node e2e/journey.cjs` | 45 checks passed |
| `node e2e/a11y.cjs` | 68 checks passed: 0 axe violations (WCAG 2.1 A/AA) on 28 page views incl. dark theme and 390 px; skip link first and focus moves to content; focus indicators present |
| `python scripts/load_check.py` (4 users × 6 analyses, warm model) | 0 errors; `/health` p95 < 0.01 s; upload ≈ 2.3 s; analysis p50 1.00 s, p95 1.09 s; wall 10.2 s |
| `streamlit run app/streamlit_app.py` (legacy) | starts, `/_stcore/health` ok, page renders without errors |

**Not verified**
Screen-reader session by a person; production deployment behind a real proxy/TLS (DEPLOYMENT.md is guidance); large-scale load; Windows run of the maintenance commands (they use only `pg_dump`/`pg_restore`, `zipfile` and paths built with `pathlib`); real Gemini calls.

---

## 2026-11-29 — Phase 8: release candidate and owner-laptop verification

**Clean-checkout procedure**
`git clone -b phases-7-8` from a bundle of the branch into a new folder; new virtual environment (Python 3.12.3) from `requirements.txt` only; `npm ci`; `.env` copied from `.env.example` with only `DATABASE_URL` changed; new empty PostgreSQL 16.15 databases; empty Hugging Face cache (the embedding model downloaded during the run); NLTK corpora unzipped into a fresh folder (the documented manual fallback — `python -m nltk.downloader` hung behind this container's proxy).

**Found during Phase 8 and fixed**
- *Text cleaning did not match the shipped index.* Rebuilding `faiss_index/` in the clean clone produced different vectors (max difference 0.11) and different `cleaned_description` for 2,251 of 2,277 jobs. Cause: the committed index was built with the NLTK stopwords and WordNet corpora, which `pip install` does not download; without them `preprocessing/text_cleaner.py` silently falls back to a short stop-word list and no lemmatization, so resumes were cleaned differently from the indexed jobs. With the corpora the rebuild matches the committed index (max difference 3e-7, all cleaned texts equal). Fix: setup step `python -m nltk.downloader stopwords wordnet`; `/ready` reports `text_cleaning` and `degraded` when it does not match; test `test_shipped_index_was_built_with_the_current_text_cleaning`. Every earlier phase's runs in this log used the fallback mode.
- `test_cleaning_is_idempotent` failed with the corpora installed (WordNet lemma chains such as `css → cs → c`); renamed `test_cleaning_is_stable_when_repeated`, exact in fallback mode and ≥ 99 % stable with WordNet.
- Vite 8.4 warning about `__dirname` in `vite.config.ts`.
- Stale docs: `alembic current` expected `0001`; database retention/backup sections; README version and limitations.

**Results on the clean clone (commit `7a69314`)**

| Command | Result |
|---|---|
| `alembic upgrade head` on an empty database; `alembic current` | `0003 (head)` |
| `python -m pytest tests -q` (SQLite, NLTK corpora installed) | 263 passed, 3 skipped (2 manual Gemini; backup drill needs PostgreSQL) |
| same with `TEST_DATABASE_URL` (PostgreSQL 16.15, `pg_dump` on PATH) | 264 passed, 2 skipped (manual Gemini) |
| `python tests/evaluate_skill_extraction.py` | held-out test: micro P 98.7 / R 100 / F1 99.3 (unchanged) |
| `npm ci`; `npm run lint`; `npm test`; `npm run build` | 0 vulnerabilities; no findings; 7 files / 34 tests passed; OK (436 kB main chunk) |
| `/ready?check=true` | `ready`: database ok `0003`, FAISS available, index valid, text cleaning `nltk` |
| `node e2e/journey.cjs` against the production build (`vite preview`) | 45 checks passed |
| `node e2e/a11y.cjs` against the production build | 68 checks passed, 0 axe violations |
| `python scripts/load_check.py` | 0 errors; analysis p50 1.10 s, p95 1.39 s; upload ≈ 2.5 s |
| `python -m backend.maintenance check-storage` after the journeys | 0 missing, 0 orphans |
| `python build_index.py` (with corpora) | 2,277 vectors, identical to the committed index (max |Δ| 3e-7) |
| `git status` after everything | clean (`.env`, `storage/`, `logs/`, `dist/`, `node_modules/` ignored) |
| Secrets scan (`git grep` for API-key/private-key patterns, tracked `.env`/db/log files) | none found |
| Absolute paths in tracked source | none (one `/home/` inside a job-posting URL in the dataset) |

Without the NLTK corpora (fresh machine before the download step) the same suite gives 262 passed, 4 skipped on SQLite (the index-consistency test is skipped) and `/ready` says `degraded`.

**Not verified**
Windows (PowerShell commands are written for it but were not executed); FAISS on Windows; real Gemini; production deployment; screen reader; push to GitHub (no credentials here — the owner pushes `phases-7-8`).

## 2026-11-29 — Gemini SDK migration verification

- Replaced runtime usage of the end-of-life `google-generativeai` package with `google-genai==2.34.0`; centralized lazy client keeps the existing `GEMINI_API_KEY`, configured model, JSON output, timeout/retry behavior, and Pydantic validation. Legacy helper entry points now reuse this client.
- Removed `google-generativeai` and its exclusive `google-ai-generativelanguage` dependency; retained `google-api-core` because another pinned dependency requires it. Updated compatible `google-auth` and added the new SDK's missing pinned dependencies.
- Verification: complete `tests` suite with `--basetemp=./.pytest_tmp`: 264 passed, 4 skipped, 5 warnings. Two opt-in live Gemini tests separately passed (2 passed). `pip check` clean.
- Skips: two live checks are opt-in (passed separately); PostgreSQL backup drill requires `TEST_DATABASE_URL` and `pg_dump`; NLTK corpus test requires local stopwords/WordNet corpora.
- The five suite warnings are SWIG-generated deprecations (`SwigPyPacked`, `SwigPyObject`, `swigvarlink`) emitted by the `faiss-cpu` 1.15.1 extension; no warning suppression or risky FAISS upgrade was applied. The deprecated Gemini SDK warning is absent.
- No database migrations were run. `.env` was not modified and credentials were not printed.

## 2026-11-29 — AI runtime interpreter and saved progress

- Confirmed the request failure environment mismatch: project `.venv` uses `D:\projects-personal\talentsync-ai-resume-screening-platform\.venv\Scripts\python.exe` with `google-genai==2.34.0` and clean `pip check`; the default `python` on PATH resolves to `C:\Program Files\Python312\python.exe`, where `from google import genai` fails with `ModuleNotFoundError: No module named 'google'`. The server process itself could not be inspected through Windows CIM in this session; setup commands now invoke Uvicorn as a module through the explicit `.venv` interpreter.
- Gemini call logs now include only the exception's missing module name for `ModuleNotFoundError`, plus response finish reason and response character count; no exception message, credentials, prompt, or response body is logged.
- Gemini requests now include the matching Pydantic response schema, preserve JSON MIME type and model, and allow one bounded corrective generation after schema validation failure. The configured schema is accepted by the installed SDK.
- Added migration `0004` and owner-scoped saved AI artifacts. Successful roadmap/feedback generations persist as separate records; stable UUIDs identify roadmap milestones/checklist items and feedback recommendations. Progress updates are transactionally persisted, and source analysis/account deletion cascades to saved artifacts.
- Verification after implementation: full backend suite 269 passed, 6 skipped, 5 SWIG warnings; frontend lint passed, 36 tests passed, TypeScript and Vite production build passed.
- Live Gemini checks with the schema-constrained request: Coach service, Roadmap service and Resume Feedback API passed (3 passed). The Career Roadmap API attempt received provider HTTP 429/quota exhaustion (ai_rate_limited) and did not produce a valid endpoint success in this final run. Earlier before schema constraint, both live API routes passed; recheck this route after provider quota resets. All real calls used synthetic test content.
- Migration `0004` was tested via temporary SQLite only; it was not applied to the configured PostgreSQL database. PostgreSQL backup drill and NLTK corpus test remain skipped for their documented requirements.

## 2026-12-01 — PostgreSQL migration and live AI endpoint verification

- Read-only inspection confirmed configured database `talentsync` at revision `0003`; applied the additive migration `0003 -> 0004` using Alembic.
- Verified the live database now reports revision `0004` and contains `saved_ai_artifacts`.
- Ran the real-provider synthetic checks using `.venv` and an isolated temporary SQLite test database: Coach service, Roadmap service, `/ai/resume_feedback`, and `/ai/career_roadmap` all passed (4 passed, 5 pre-existing SWIG/FAISS deprecation warnings). No test users or resumes were inserted into PostgreSQL; `.env` contents and the API key were not printed.
- No Uvicorn server is currently listening on port 8000. Foreground startup did not bind within the check window in this environment, so successful live API checks refer to FastAPI endpoint tests through its test client, not an externally bound Uvicorn socket.

## 2026-12-01 — Career roadmap response truncation

- Diagnosed the reported `/ai/career_roadmap` 502 from provider logs: Gemini returned `MAX_TOKENS`, leaving incomplete JSON on both attempts. The Resume Coach's correction retry succeeded in the reported session.
- Raised the structured output budget to 8192 tokens only for `career_roadmap`; all other AI purposes, including Resume Coach, retain 4096. Kept the configured model, retry behavior, response schema validation, and API error handling.
- Bumped the roadmap prompt version and aligned its Pydantic schema and instructions to a concise maximum of six steps, five learning topics and four completion criteria per step, reducing oversized outputs while retaining the roadmap fields and requirements.
- Verification: focused AI tests 34 passed; real Gemini roadmap service and `/ai/career_roadmap` API checks 2 passed; full backend suite 270 passed, 6 skipped. The skips are opt-in live checks, the PostgreSQL backup drill, and the NLTK corpus test. Five existing SWIG/FAISS deprecation warnings remain.
- Live checks used synthetic test content and the API test client with temporary SQLite. No database migration or `.env` edit was made; no credential was printed.
