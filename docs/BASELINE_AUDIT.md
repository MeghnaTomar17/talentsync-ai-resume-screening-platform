# TalentSync — Phase 0 Baseline Audit

> **Update 2026-11-12:** Phases 1–3 have since been implemented; several BROKEN/ABSENT items below are fixed. This file records the state at commit `fd8654a`. Current status: `docs/ENGINEERING_LOG.md`.

Phase 0 of `TalentSync_Master_Product_Specification.md` (§2.3, §18 Phase 0, §22).
No application code was changed. This file and one entry in `docs/ENGINEERING_LOG.md` are the only additions.

Status labels: `VERIFIED` (run and observed) · `PARTIALLY VERIFIED` · `NOT VERIFIED` · `BROKEN` · `LEGACY`.

---

## 1. Repository identity

| Item | Value |
|---|---|
| Remote | `https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform.git` (public; anonymous clone works) |
| Audited commit | `fd8654a1414cb92dd559bc872bdd84bcb333aad5` — `origin/main`, "Updated knowledge base dictionary" (2026-09-30) |
| Branch for this audit | `phase0-baseline-audit` (created from `origin/main`, no upstream set, **not pushed**) |
| Local `main` on this laptop | `a215ab7` — **1 commit behind `origin/main`** (missing `knowledge_base/verified_skills.json`). Left untouched. |
| Other local branch | `feature/skill-extraction-and-roadmap` = `a215ab7`; it no longer exists on GitHub |
| Working tree before audit | clean |
| Other folders next to the repo | `talentsync-ai-resume-screening-platform-main/` (ZIP copy of an older state + `__pycache__`, `.pytest_cache`, `logs/`; not a git repo — **do not edit**), `claude_handoff.txt` (1 MB file; its content is an unrelated physics lecture transcript, not TalentSync context, even though `CLAUDE.md` points to it), `_to_delete/` (old scratch output) |

## 2. Actual directory structure (tracked files)

```
backend/            FastAPI app: main.py (routes), models.py (Pydantic), core/ (config, errors, logger, envelope), services/ (6 thin services)
pdf_parser/         PyMuPDF / pdfplumber / pypdf parsers + EasyOCR fallback + heuristic quality selector
preprocessing/      text_cleaner, regex_skill_extractor, skill_normalizer (vocabulary), skill_categorizer, skill_extraction_pipeline, llm_skill_extractor (Gemini)
matching/           semantic_matcher (all-MiniLM-L6-v2), ats_scorer (formula), skill_gap (partial matches)
retrieval/          faiss_retriever (IndexFlatIP build/load/search)
utils/              extraction_quality, explainability, llm_feedback (Gemini), career_roadmap (Gemini)
knowledge_base/     verified_skills.json (151 entries) — not used by any code
faiss_index/        job_index.faiss + job_metadata.pkl (prebuilt, 12 MB)
datasets/           jobs.csv (2,277 jobs), resumes.csv (2,484 rows, 56 MB), Resume/ (2,484 PDFs in 24 category folders)
frontend/           React 19 + TypeScript 6 + Vite 8 + Tailwind 4 + React Query + axios
app/                streamlit_app.py (legacy)
tests/              pytest suite + skill-extraction evaluation script
docs/               AUDIT.md, ENGINEERING_LOG.md, SKILL_EXTRACTION_EVALUATION.md (+ this file)
notebooks/          3 exploration notebooks
sample_resume/      sample.pdf (dataset resume)
temp_resume.pdf     a real candidate resume — TRACKED IN GIT (see §11, S1)
build_index.py, requirements.txt, .env.example, CLAUDE.md, README.md, roadmap.md
```

Tracked files: 2,615 (2,484 are corpus PDFs).

## 3. Canonical request flow (React → FastAPI)

```
ResumeUploadPage ── POST /upload_resume?enable_ocr=true (multipart PDF)
   └ ResumeService: save to uploads/<uuid>.pdf → pdf_parser pipeline → advanced_clean_text → delete file (finally)
   ← {resume_text (original), cleaned_text, extraction_metadata}
   → sessionStorage "talentsync.upload"
ResumeUploadPage ── POST /analyze_resume {resume_text: ORIGINAL text, enable_llm:false, job_description?, job_title?}
   ├ skills       : SkillService.extract_skills(original text)                 ← correct (spec §6.4)
   ├ retrieval    : FAISS top-5 on cleaned text (TF-IDF fallback on exception)
   ├ semantic     : best FAISS job, or embedding similarity vs provided JD
   ├ job skills   : same extractor on original job description
   ├ gaps         : matching/skill_gap.analyze_skill_gaps
   ├ quality      : utils/extraction_quality on cleaned text
   └ ATS + explanation: _score_resume_against_job (shared with /rank_candidates)
   → sessionStorage "talentsync.analysis"
ResumeCoachPage   ── POST /resume_feedback  (fires automatically on page visit — see S3)
CareerRoadmapPage ── POST /career_roadmap   (fires automatically on page visit)
CandidateRankingPage ── N × /upload_resume, then POST /rank_candidates (≤50 texts, sequential)
```

## 4. Feature status

| Feature | Status | Evidence |
|---|---|---|
| Backend startup (`uvicorn backend.main:app`) | **VERIFIED (Linux, Py 3.12)** | Ready in ~6 s; `/health` 200 |
| PDF upload + multi-parser extraction | **VERIFIED** | `sample.pdf` → PyMuPDF, 4,985 chars, 0.44 s |
| Temp-file deletion after parse | **VERIFIED** | test `test_upload_parses_pdf_and_deletes_file` |
| OCR fallback | **PARTIALLY VERIFIED** | Unit-tested with mocks; triggered on a fake PDF (4.2 s); never verified on a real scanned resume |
| Failed/empty parse → structured error | **BROKEN** | Text file renamed `.pdf` and a blank PDF both returned **HTTP 200 `success:true` "Resume parsed successfully"** with empty text |
| PDF signature / size / page limits | **BROKEN (absent)** | Only the `.pdf` extension is checked; no size or page limit |
| Skill extraction from original text (React/API path) | **VERIFIED** | `backend/main.py` passes `request.resume_text`; frontend sends `resume_text` |
| Skill extraction in Streamlit path | **LEGACY / BROKEN** | Extracts from cleaned text (loses C#, .NET, ASP.NET — reproduced) |
| Symbol skills (C++, C#, .NET, Node.js, CI/CD, ASP.NET, F#) | **VERIFIED** on original text | Probe in §8 |
| Skill normalization + categorisation | **VERIFIED** | tests pass |
| Labelled extraction evaluation | **VERIFIED (small set only)** | 74 TP / 1 FP / 0 FN reproduced exactly (6 resumes) |
| `knowledge_base/verified_skills.json` | **NOT USED** | No code references it; content needs curation (§8.3) |
| Embeddings `all-MiniLM-L6-v2` | **VERIFIED** | dim 384; downloads from Hugging Face on first use (no pinned revision/offline cache) |
| FAISS retrieval | **VERIFIED (Linux)** / **NOT VERIFIED (Windows)** | §7 |
| TF-IDF fallback | **PARTIALLY VERIFIED** | Code path exists; only catches Python exceptions, not a native crash |
| ATS score 0.40/0.30/0.30 | **VERIFIED** | `matching/ats_scorer.py` named constants; tests; live breakdown matches formula |
| Score explanation | **VERIFIED** | breakdown components/contributions equal formula inputs |
| Matched / partial / missing skills | **VERIFIED** | live JD probe; partial matches do not change score |
| Shared scoring for analyze + rank | **VERIFIED** | both call `_score_resume_against_job` |
| `/rank_candidates` | **VERIFIED** | sorted by ATS; 51 candidates → 422; ties keep input order (undocumented) |
| Gemini feedback / roadmap | **NOT VERIFIED (live)** | No key; without key both return HTTP 502 with a safe message (verified) |
| Gemini consent | **BROKEN (absent)** | §11 S3, S4 |
| Database / persistence | **ABSENT** | No DB, ORM or migrations; state lives in browser `sessionStorage` |
| Authentication | **ABSENT (UI only)** | `useAuthForm` shows "Authentication is not connected yet"; `/app/*` unprotected |
| Frontend build + type-check | **VERIFIED** | §6 |
| Frontend lint (oxlint) | **VERIFIED** | no findings |
| Frontend tests | **ABSENT** | no test runner configured |
| Streamlit app | **LEGACY** | not run in this audit |

## 5. Runtime and dependency versions

Verified environment (cloud Linux container; owner's Windows laptop **not** tested):

| Component | Version |
|---|---|
| Python | 3.12.3 (venv via `uv`), torch CPU wheel index |
| faiss-cpu | 1.15.1 |
| torch | 2.12.0+cpu |
| numpy | 2.4.6 |
| sentence-transformers / transformers | 5.5.1 / 5.9.0 |
| fastapi / starlette / uvicorn | 0.142.2 / 1.1.0 / 0.48.0 |
| pydantic / pydantic-settings | 2.13.4 / 2.11.0 |
| pymupdf / pdfplumber / pypdf / easyocr | 1.25.5 / 0.11.9 / 5.3.0 / 1.7.2 |
| google-generativeai | 0.8.6 (package is end-of-life; emits FutureWarning) |
| Node / npm | 22.23.4 / 10.9.9 |
| Frontend | react 19.2, typescript ~6.0.2, vite 8.1.1, tailwindcss 4.3, lockfile present |

Requirement resolution (`uv pip compile`, Windows target): Python 3.10 **unsatisfiable** (contourpy/numpy/pandas need ≥3.11); 3.11, 3.12, 3.13 resolve.
Note: `__pycache__` in the local folders is `cpython-310`, so the environment previously used on this laptop was **Python 3.10**, which cannot install the current `requirements.txt`. Whatever environment produced the Windows FAISS crash was therefore not built from this file.

`requirements.txt` is a full `pip freeze` (~190 pins) including Jupyter, Streamlit, spaCy, seaborn, torchvision/torchaudio etc. that the API does not import. Not changed in Phase 0.

## 6. Commands run and exact results

| # | Command | Where | Result |
|---|---|---|---|
| 1 | `uv venv -p 3.12 && uv pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match` | cloud Linux | success, 3 m 44 s |
| 2 | `python -m pytest tests -q -rs -p no:cacheprovider` | cloud Linux, Py 3.12 | **65 passed, 0 failed, 0 skipped, 7 warnings, 22.1 s** (warnings: SWIG DeprecationWarnings from faiss, google.generativeai end-of-life FutureWarning, hf_xet deprecation) |
| 3 | `python tests/evaluate_skill_extraction.py` | same | raw: recall 100.0 %, precision 98.7 % (TP 74, FP 1 = Oracle Database, FN 0); cleaned: recall 86.5 %, precision 98.5 % |
| 4 | `uvicorn backend.main:app --port 8765` + curl probes | same | §4 and §11 |
| 5 | FAISS integrity script (read index, metadata, norms, rebuild 20 vectors) | same | §7 |
| 6 | Corpus triage run: extractor over all 2,484 `resumes.csv` texts | same | 68 s; §8.2 |
| 7 | `npm ci` | `frontend/`, cloud | 113 packages, 4 s |
| 8 | `npm run build` (`tsc -b && vite build`) | same | **success**, exit 0; warning: JS chunk 757.8 kB (>500 kB) |
| 9 | `npm run lint` (oxlint) | same | no findings |
| 10 | `uv pip compile requirements.txt --python-platform windows --python-version 3.10/3.11/3.13` | cloud | 3.10 unsatisfiable; 3.11, 3.13 OK |

Test inventory: 45 test functions / 65 cases in `test_api.py`, `test_ats_scoring.py`, `test_pdf_parser.py`, `test_skill_extraction.py`, `test_skill_normalizer.py`. `test_api.py` mocks retrieval except one real-FAISS integration test (runs only if index files exist). Gemini is mocked everywhere.

Not run: Streamlit app, Windows install, live Gemini, OCR on a real scan, browser UI walkthrough/responsive checks, Python 3.11/3.13 test runs.

## 7. FAISS investigation

**On Linux (Py 3.12, faiss-cpu 1.15.1, torch 2.12 CPU): no problem.**

| Check | Result |
|---|---|
| `import faiss` | OK, 0.03 s; both import orders (`torch→faiss`, `faiss→torch`) OK |
| Index type / metric | `IndexFlatIP`, METRIC_INNER_PRODUCT |
| Vectors / dimension | 2,277 × 384 = metadata count = `jobs.csv` rows; titles match row-for-row |
| Normalisation | all norms in [0.9999999, 1.0000001], all finite |
| Rebuild consistency | re-embedding first 20 cleaned descriptions: max abs diff 2.2e-7 |
| Top-k sanity | "python django rest api…" → Django Developer ×3 (0.49) |
| Out-of-domain | "registered nurse…" → Java Developer (0.45); "accountant tally gst…" → Database Administrator (0.30) |
| Empty query | returns a job (score 0.19) instead of "no result" |

**Findings**

1. **F1 — crash is not reproducible here and no Windows evidence is recorded in the repo.** Neither `docs/AUDIT.md` nor the engineering log contains the crash output. Most likely causes to test on Windows, in order: (a) mixed environment — the old Python 3.10 venv cannot be built from the current `requirements.txt`, so it had different numpy/faiss/torch builds (numpy ABI mismatch is a classic native crash); (b) two OpenMP runtimes in one process (torch ships Intel `libiomp5md.dll`, faiss its own) → `OMP: Error #15` or access violation, typically order-dependent; (c) a `faiss-cpu` wheel/CPU-instruction mismatch.
2. **F2 — architectural (verified in code): the TF-IDF fallback cannot protect against this crash.** `backend/services/retrieval_service.py` imports `retrieval.faiss_retriever` at module load, which imports `faiss` and `sentence_transformers`. A native crash kills the whole API process at startup; the `try/except` around retrieval only handles Python exceptions.
3. **F3 — `/health` reports `faiss_retrieval: "ready"` when the two files exist**, without loading them (spec §10.4 violation).
4. **F4 — job dataset is tech-only** (15 titles, e.g. Java Developer, DevOps Engineer, Wordpress Developer), while 2,246 of 2,484 corpus resumes are non-IT categories. Recommendations for non-tech resumes are semantically meaningless, and the "semantic" ATS component is computed against an irrelevant job when no JD is supplied. Dataset jobs are also not labelled as sample data in the UI.
5. Embedding model is fetched from Hugging Face on first request; no pinned revision or offline cache instructions.

**Windows diagnostic for the owner** (PowerShell, repo root, inside the project venv) — run each line separately and record the output:

```powershell
python -c "import sys, platform; print(sys.version, platform.platform())"
python -c "import numpy, faiss; print(numpy.__version__, faiss.__version__)"
python -c "import faiss, torch; print('faiss then torch OK')"
python -c "import torch, faiss; print('torch then faiss OK')"
python -c "import faiss; i=faiss.read_index('faiss_index/job_index.faiss'); print(i.ntotal, i.d)"
python -X faulthandler -c "import backend.main"
```

If a line exits without output, note which one; `-X faulthandler` prints the native stack. Fixing F1 is not part of Phase 1 (proposed for Phase 2 together with F2/F3).

## 8. Skill extraction — verified behaviour

### 8.1 Extraction paths

| Path | Input to extractor | Status |
|---|---|---|
| `/analyze_resume` resume skills | original text | OK |
| `/analyze_resume` & `/rank_candidates` job skills | original JD / dataset `job_description` | OK |
| `/rank_candidates` candidates | original text (frontend sends `resume_text`) | OK |
| Streamlit (API call) | `cleaned_text` sent to `/analyze_resume` (correction 2026-11-12: the request is sent as JSON; the earlier note that it was sent as form data was wrong — `call_api` uses `json=` when no file is attached) | LEGACY / BROKEN (fixed in Phase 1) |
| Streamlit local fallback | `advanced_clean_text(...)` | LEGACY / loses symbol skills |
| `extract_skills()` / `extract_skills_simple()` defaults | `enable_llm=True` by default — any new caller that forgets the flag sends text to Gemini | RISK |
| API `enable_llm=true` | sends up to 8,000 chars of resume to Gemini when a key is set, no consent; LLM output bypasses the vocabulary filter | RISK (S4) |

### 8.2 False positives / ambiguity (probes run in this session)

| Input | Extracted | Problem |
|---|---|---|
| "Built ETL jobs with Apache Spark" | Apache Spark **+ Apache HTTP Server** | alias `apache` matches inside "Apache Spark" |
| "Sales executive at Shell India" | Shell Scripting | company name |
| "Maintained power transformers" | Hugging Face Transformers | domain word |
| "conical flask in the chemistry lab" | Flask | domain word |
| "Frameworks: Spring, Hibernate" | **Spring Boot** | Spring inflated to Spring Boot |
| "Delivered a presentation to the board" | Presentation Skills | generic word |
| "Installed windows and doors" | Windows | generic word |
| "Administered 5 ml doses" | Machine Learning | unit `ml` |
| "Worked at Nest Realty" | NestJS | company name |
| "Accountant at Oracle Towers Realty" | Oracle Database | known (B19) |
| "Helped spark interest" | Apache Spark | verb |
| "Excel at customer service" | Microsoft Excel | verb at sentence start |
| "Wrote services in Go and Python" | Python only (Go missed) | Go only accepted inside lists |
| "Built apps with React Native" | React Native **+ React** | double count |

Corpus triage (unlabelled — **counts, not error rates**): over 2,484 resumes, Microsoft Excel 908, Windows 373, Presentation Skills 353, Oracle Database 171, C 121, R 46, Shell Scripting 31, Apache HTTP Server 19, Hugging Face Transformers 8, NestJS 4; 130 resumes yield zero skills. These are review priorities for the labelled set, not ground truth.

### 8.3 Other extraction facts

- No evidence/snippet, source section, per-skill method, or extractor/vocabulary version is returned. `confidence_score` is an average of fixed constants (0.5/0.7/0.8/0.9/1.0), not a calibrated probability.
- Vocabulary lives in Python dicts (`SKILL_ALIASES` ≈ 330 aliases, categories in `skill_categorizer.py`); no version identifier.
- `knowledge_base/verified_skills.json`: 151 entries, 25 marked `valid:false`; 39 inconsistent category labels (e.g. Angular → "Backend Framework", "Demographic", "Marital Status", "Gender"); contains non-skill tokens apparently taken from one real resume (personal-detail words and a place name). **Must not be wired in as-is**; it can seed a reviewed taxonomy only after curation.
- The labelled set is 4 synthetic + 2 PDF resumes (one is `temp_resume.pdf`). No train/validation/test split exists; the quality gate (≥95 % recall/precision) is measured on the same cases used to tune the rules.

## 9. API schemas and data models (current)

Envelope (all routes): `{success, message, data, timestamp, processing_time}` — `backend/core/responses.py`. Errors: `TalentSyncError` subclasses → 400/404/502; validation → 422; unhandled → 500 "Internal server error" (no traceback leaked — verified).

| Route | Request | Response `data` |
|---|---|---|
| `GET /` , `GET /health` | — | info / `{status, version, services}` |
| `POST /upload_resume?enable_ocr=` | multipart `file` | `{resume_id: null, resume_text, cleaned_text, extraction_metadata}` |
| `POST /analyze_resume` | `{resume_text, enable_llm=false, job_description?, job_title?}` | skills, categories, `skill_confidence`, top_jobs, best_match, matched/missing/partial, scores, `quality_report`, `score_breakdown`, `explanation[]`, `job_source` |
| `POST /rank_candidates` | `{job_description, job_title?, candidates[1..50]{candidate_id, resume_text}, enable_llm}` | `{job_title, job_skills, candidates[], summary}` |
| `POST /resume_feedback` | `{resume_text, resume_skills, job_title?, job_description?, missing_skills}` | `{feedback (markdown), suggestions[]}` |
| `POST /career_roadmap` | `{resume_skills, missing_skills, target_role?}` | `{target_role, roadmap (markdown), recommendations[]}` |

No persisted data models exist. Frontend types mirror these in `frontend/src/types/api.ts`.

## 10. Frontend status

- Routes: `/`, `/auth/{login,register,forgot-password}`, `/app` (dashboard), `/app/{upload,analysis,coach,roadmap,ranking}` — no route guards, no recruiter/candidate split.
- State: `sessionStorage` (`talentsync.upload`, `talentsync.analysis`) holds full resume text; `localStorage` holds theme and is read for an `auth_token` that nothing ever sets.
- Inert controls (verified in `layouts/AppLayout.tsx`): mobile "Open navigation" button, "Notifications" button, profile menu button (hard-coded name "Meghna", initials "MS").
- Auth forms only validate and toast "Authentication is not connected yet."
- Build output 757.8 kB JS in one chunk.
- Not done in Phase 0: visual/responsive/accessibility review in a browser.

## 11. Security and privacy gaps (verified)

| # | Severity | Finding |
|---|---|---|
| S1 | **Critical** | `temp_resume.pdf`, described in `docs/AUDIT.md` as a "real candidate resume (git-ignored, contains PII)", **is tracked and published in the public GitHub repo** (added before the `.gitignore` rule; present since early commits). `.gitignore` does not untrack files already committed. Removing it from future commits is simple; removing it from history needs a history rewrite + force-push — an owner decision. |
| S2 | High | Validation errors (422) echo the full request body (`exc.errors()` includes `input`) both in the HTTP response and in the log file — resume text gets written to `logs/`. Verified with `/rank_candidates`. |
| S3 | High | Coach and Roadmap pages call Gemini automatically when opened (`useQuery` with `enabled`), sending resume text/skills with no consent step. Streamlit also calls Gemini automatically after analysis. |
| S4 | High | `enable_llm=true` on `/analyze_resume` or `/rank_candidates` sends resume text to Gemini with no consent check. |
| S5 | High | No authentication or authorization on any endpoint. |
| S6 | High | CORS: `allow_origins=["*"]` with `allow_credentials=True` → Starlette reflects any origin (verified: `Origin: https://evil.example` echoed with credentials allowed). |
| S7 | Medium | No upload size limit, no PDF signature check, no page limit, OCR runs on non-PDF garbage (4.2 s per request); no rate limiting. |
| S8 | Medium | Original client filename logged on every upload. |
| S9 | Medium | Full resume text kept in browser `sessionStorage`. |
| S10 | Low | `google.generativeai` SDK is end-of-life; model name hard-coded in `llm_skill_extractor.py` (ignores `GEMINI_MODEL`); no timeouts configured. |

Also: `CLAUDE.md` says "This file is the short version; context in `../claude_handoff.txt`" — that file is not TalentSync material. `docs/AUDIT.md` states the folder "is not a git repository" and that `temp_resume.pdf` is git-ignored; both are stale/incorrect.

## 12. Database and authentication status

- Database: **none**. No PostgreSQL driver, ORM or migration tool in `requirements.txt`. (Phase 3.)
- Authentication: **none** on the backend; frontend screens are UI-only.

## 13. Local setup requirements (as they are today)

- Python **3.11–3.13** (3.12 verified). Python 3.10 cannot install `requirements.txt`.
- Node 22 + npm (lockfile present).
- First API request downloads `all-MiniLM-L6-v2` (~90 MB) from Hugging Face; EasyOCR downloads its models on first OCR run.
- Optional `GEMINI_API_KEY` in `.env`.
- Backend: `uvicorn backend.main:app --reload` from repo root. Frontend: `cd frontend; npm ci; npm run dev` (`VITE_API_BASE_URL`, default `http://localhost:8000`).
- Windows PowerShell setup guide not yet verified on a Windows machine (spec §16, later phase).

## 14. Session record — what was done in Phase 0 (2026-11-12)

Requested by the owner: run Phase 0 only, document what was done, then commit without AI attribution.

1. Read the full specification (2,243 lines) and every backend, pipeline, test and key frontend file.
2. Compared the three folders in `Desktop\Meghna`; identified `talentsync-repo` as the real git checkout and found local `main` one commit behind GitHub.
3. Cloned the public GitHub repo into a separate cloud Linux sandbox (Python 3.12) and ran installs, tests, evaluation, backend probes and the frontend build there. Nothing was installed on this laptop.
4. Probed the running API with a real PDF, a fake PDF, a blank PDF, empty text, a 51-candidate batch, `enable_llm`, Gemini endpoints without a key, and a foreign CORS origin.
5. Verified FAISS index integrity and import behaviour; prepared a Windows diagnostic (§7).
6. On this laptop: enabled git lock-file cleanup for the session, ran `git fetch origin` (updates `origin/main` only), created branch `phase0-baseline-audit` from `origin/main`, added this file and an engineering-log entry, committed with the repository's configured author. Local `main` and `feature/skill-extraction-and-roadmap` were not changed. **Nothing was pushed.**
7. No application source, tests, dependencies or configuration were modified.

## 15. Proposed Phase 1 plan — Resume extraction reliability

Goal: trustworthy, measurable skill extraction on the canonical path, without changing ATS weights, routes or the React flow.

### 15.0 Pre-requisite owner decisions (blocking)

- **D-A (S1):** stop tracking `temp_resume.pdf` (`git rm --cached` + keep it local) in a separate commit before Phase 1; decide separately whether to rewrite public history.
- **D-B:** who verifies labels. Proposal: labels are drafted during Phase 1; each case is marked `reviewed: false` until the owner/team confirms it. Only reviewed cases count toward reported metrics.
- **D-C (Streamlit):** proposal — minimal legacy fix only: extract skills from original text (one line) and stop auto-calling Gemini; no new features.

### 15.1 Work items (in order)

| # | Change | Files | Tests |
|---|---|---|---|
| 1 | **Labelled dataset v2**: move cases to a data file with `id`, `source`, `split` (dev/validation/test), `expected`, `acceptable`, `reviewed`; ~60 resumes split by resume (≈35 dev / 10 val / 15 held-out test), covering IT and non-IT corpus categories, symbol skills, ambiguous terms, company/product traps, multi-column, sparse/no-skill resumes and project-embedded skills. Keep the original 6 cases as the frozen v1 baseline. `temp_resume.pdf` removed from evaluation (replaced by a synthetic equivalent). | `tests/skill_extraction_cases.py` → `tests/data/skill_labels.json` (+ loader), `tests/evaluate_skill_extraction.py` | evaluator prints micro/macro P/R/F1, per-resume, per-category, symbol-skill and ambiguous-alias metrics per split; held-out split never used for rule tuning |
| 2 | **Baseline numbers** on v2 before any rule change (recorded in `docs/SKILL_EXTRACTION_EVALUATION.md`). | docs | — |
| 3 | **Ambiguity fixes** for the verified false positives in §8.2: `apache` alone only when not followed by a known Apache product; `spring` → `Spring` (not Spring Boot) unless "Spring Boot"; context rules for Oracle/Shell/Nest/Transformers/Flask/Excel/Windows/Presentation/`ml`/`spark` (require technical context: skills section, nearby technical terms, or exact multi-word forms); Go accepted in prose when adjacent to technical context ("in Go", "Go and Python"); suppress React when only React Native matched. Precision first. | `preprocessing/skill_normalizer.py`, `preprocessing/regex_skill_extractor.py` | one regression test per fixed case in `tests/test_skill_extraction.py` |
| 4 | **Evidence + version (additive)**: each skill gets `evidence` (short snippet), `section` (simple heading detection: Summary/Skills/Experience/Projects/Education/Certifications), `method` (`alias`/`list_only`/`case_sensitive`/`context`); pipeline returns `extractor_version` and `vocabulary_version`. New optional `skill_details[]` field in `/analyze_resume`; existing `extracted_skills: string[]` unchanged so React keeps working. | `preprocessing/regex_skill_extractor.py`, `preprocessing/skill_extraction_pipeline.py`, `backend/services/skill_service.py`, `backend/models.py`, `frontend/src/types/api.ts` (type only) | schema test; evidence must be a substring of input |
| 5 | **Privacy-safe defaults**: `extract_skills`/`extract_skills_simple` default `enable_llm=False`; the API ignores/rejects `enable_llm=true` until Phase 6 consent exists. | `preprocessing/skill_extraction_pipeline.py`, `backend/main.py` | test that Gemini module is never imported/called by API extraction |
| 6 | **Taxonomy**: do not wire `verified_skills.json` as-is. Add a version constant and a consistency test (every alias maps to a canonical with a category; no duplicate/conflicting aliases). A reviewed JSON taxonomy can replace the dicts in a later step if the owner wants it. | `preprocessing/skill_categorizer.py`, `tests/test_skill_normalizer.py` | consistency test |
| 7 | **PDF→API regression tests**: generate small test PDFs in the test (PyMuPDF) containing C++/C#/.NET/Node.js and trap phrases; run `/upload_resume` → `/analyze_resume` end to end (retrieval mocked). | `tests/test_api.py` | new tests |
| 8 | Streamlit minimal legacy fix (if D-C approved). | `app/streamlit_app.py` | — |
| 9 | Docs: evaluation method, metrics per split, limitations, no-ground-truth statement; engineering log; correct stale `docs/AUDIT.md` lines. | `docs/*` | — |

### 15.2 Risks

- Context rules can lower recall (e.g. "Go" in prose); every change is measured on dev/validation before acceptance, and the precision/recall trade-off is documented.
- Fewer false positives change skill-overlap scores and therefore ATS scores (weights unchanged). Will be reported with before/after on the labelled set.
- A small, partly synthetic dataset can over-state quality; results will be reported per split with sample sizes and the held-out set evaluated once at the end.
- Drafted labels are not ground truth until reviewed (D-B).

### 15.3 Expected outcome / exit gate

- Held-out metrics reported for reviewed cases; v1 baseline kept for comparison.
- All §8.2 false positives either fixed with tests or documented as accepted limitations.
- Canonical path verified PDF→API with tests; no Gemini call possible from extraction.
- Full backend suite and frontend build/type-check re-run with exact results.

### 15.4 Deferred to Phase 2 (noted, not in Phase 1)

Upload validation and empty-parse error (BROKEN in §4), FAISS lazy import/health truthfulness (F2, F3), Windows FAISS diagnosis (F1), 422 body echo (S2), CORS (S6), non-tech job coverage (F4).
# Historical baseline note

Dependency tables and findings in this baseline describe the audited revision, not the current working tree. The `google-generativeai` end-of-life finding was addressed on 2026-11-29 by migrating runtime paths to `google-genai`; see `ENGINEERING_LOG.md`.
