# API

Base URL (local): `http://localhost:8000`. Interactive schema: `/docs` (OpenAPI, generated from the code; not served when `APP_ENV=production`).

At the current source revision, the generated OpenAPI schema contains **66 distinct method/path operations**: **61 active operations** after excluding five retained compatibility routes, of which **58 are business operations** and three are `/`, `/health`, and `/ready`. This count deduplicates by HTTP method and path. Compatibility routes are listed below for integration context and are not counted as current product operations. Recompute the count from `backend.main:app` when routes change.

## Conventions

- Every response uses one envelope:
  `{"success": bool, "message": str, "data": ..., "error_code": str|null, "timestamp": ..., "processing_time": float}`
- Failures carry a stable `error_code` (below) and a plain-language `message`; no tracebacks.
- Authentication: HttpOnly session cookie set by `/auth/register` or `/auth/login`. Browsers send it automatically (`withCredentials`).
- POST/PUT/PATCH/DELETE must send `X-Requested-With: XMLHttpRequest` (else 403 `csrf_header_missing`).
- Another user's resource → 404. Wrong role → 403 `wrong_role`. Not signed in → 401 `not_authenticated` (`session_expired`, `session_revoked`, `account_inactive`). Every route except those under *Operations*, password register/login/logout, and the Google status/start/callback/onboarding-completion routes is protected; `/auth/google/link/start` requires an authenticated password account and current-password proof. The route sweep is checked by `tests/test_hardening.py`.
- Request size: JSON bodies over `MAX_JSON_BODY_BYTES` (1 MB) and multipart bodies over one full batch → 413 `request_too_large` before parsing. Resume text fields are limited to `MAX_RESUME_TEXT_CHARS` (100,000), job descriptions to 20,000 characters (422 `validation_error`).
- Every response has `X-Request-ID` (also in the request log line) and security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control: no-store`, `Content-Security-Policy`; `Strict-Transport-Security` when `SESSION_COOKIE_SECURE=true`).

## Operations (public)

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | Liveness only (`status: alive`) |
| GET | `/ready?check=false\|true` | Database (connection + migration revision), retrieval (FAISS probe, index validation, active mode), Gemini configured, extractor versions, text cleaning (`nltk` or `fallback`; the shipped index needs `nltk`). `status`: ready / degraded (TF-IDF fallback, or NLTK corpora missing) / unknown (not checked yet) / not_ready |
| GET | `/` | API information |

## Authentication

| Method | Path | Body | Notes |
|---|---|---|---|
| POST | `/auth/register` | `email, password (10–128), display_name, role (candidate\|recruiter), organization?` | 201 + session cookie. 409 `email_taken`, 400 `weak_password`, 422 validation |
| POST | `/auth/login` | `email, password` | 401 `invalid_credentials` (same for unknown email); 429 `rate_limited` (10/min per address, 20 per 15 min per account) |
| POST | `/auth/logout` | — | Revokes the current session |
| GET | `/auth/google/status` | — | Indicates whether Google sign-in is fully configured; false by default |
| GET | `/auth/google/start` | — | Starts server-side OIDC authorization-code flow with state, nonce, S256 PKCE |
| GET | `/auth/google/callback` | Google authorization response | Exact callback URL; exchanges code server-side and validates ID-token claims |
| POST | `/auth/google/complete` | `role, display_name?, organization?` | Completes first-time Google account creation using a short-lived HttpOnly onboarding cookie |
| POST | `/auth/google/link/start` | `current_password` | Requires an authenticated password account and current-password proof; responds with the Google authorization URL |
| POST | `/auth/logout_all` | — | Revokes all sessions of the user |
| GET | `/auth/me` | — | Current user |
| DELETE | `/auth/me` | `password?` | Password accounts require the current password; passwordless Google accounts require a Google-authenticated session created within the last five minutes |

Google sign-in creates a new account only after the user selects a role. Existing accounts are never linked by email match alone. Google access/refresh tokens are discarded after callback processing. OAuth is disabled unless the feature flag, client credentials, callback, and session-signing secret are configured. See [Google OAuth deployment runbook](DEPLOYMENT.md#google-oauth-rollout-runbook).

## Candidate: resumes (role candidate)

| Method | Path | Notes |
|---|---|---|
| POST | `/resumes?enable_ocr=true` | multipart `file`. Creates resume + version 1. Nothing stored on failure |
| POST | `/resumes/{id}/versions` | multipart `file`. New version |
| GET | `/resumes` | Own resumes with latest version metadata |
| GET | `/resumes/{id}` | With all versions |
| GET | `/resumes/{id}/versions/{n}` | Metadata + extracted text |
| GET | `/resumes/{id}/versions/{n}/file` | Original PDF as attachment |
| DELETE | `/resumes/{id}` | Deletes versions, files and analyses |

Upload errors: 400 `empty_file`, 413 `file_too_large`, 415 `not_a_pdf`, 400 `pdf_corrupted`, 400 `pdf_encrypted`, 400 `pdf_no_pages`, 400 `pdf_too_many_pages`, 422 `pdf_no_text`, 429 `rate_limited`.

Extraction metadata: `parser_used, quality_indicator (0–100 heuristic, not a probability), ocr_used, page_count, pages_without_text, word_count, character_count, warnings[], recommendations[], extraction_status (ok|partial), parser_version`.

## Candidate: analyses (role candidate)

| Method | Path | Body / notes |
|---|---|---|
| POST | `/analyses` | `resume_id, version_number?, job_title?, job_description?` → saved, immutable analysis |
| GET | `/analyses?resume_id=` | Summaries, newest first |
| GET | `/analyses/{id}` | Full result (`result` = the AnalyzeResumeData fields below) |
| DELETE | `/analyses/{id}` | |

Analysis result fields: `extracted_skills, skill_details[] (skill, category, method, section, evidence, evidence_type, mentions, aliases), categorized_skills, skill_confidence (heuristic), top_jobs[] (source: sample_dataset), best_match, matched_skills, missing_skills, partial_matches, semantic_score, skill_overlap_score, ats_score, quality_report, score_breakdown (components, weights, contributions, scoring_version), explanation[], job_source (provided|dataset|none), retrieval_method (faiss|tfidf), semantic_method (embedding|tfidf), scoring_version, extractor_version, vocabulary_version, job_data_note`.

## Candidate: consent and optional AI (role candidate)

| Method | Path | Body / notes |
|---|---|---|
| GET | `/consents` | State per purpose, with the data-use description and current notice version |
| PUT | `/consents/{purpose}` | `granted, policy_version`. Purposes: `gemini_resume_feedback`, `gemini_career_roadmap`. 400 `stale_policy_version` |
| POST | `/ai/resume_feedback` | `analysis_id`. 403 `consent_required` without consent; 502 `external_service_failed` if Gemini fails |
| POST | `/ai/career_roadmap` | `analysis_id, target_role?` |
| GET | `/ai/career_roadmaps` | All of the signed-in user's saved roadmap generations, newest first |
| GET | `/ai/career_roadmaps/latest?analysis_id=` | Latest saved roadmap for an owned analysis; does not call Gemini |
| GET | `/ai/career_roadmaps/{id}` | One saved roadmap including persisted checklist progress |
| PATCH | `/ai/career_roadmaps/{id}/checklist/{item_id}` | `completed`; stable checklist ID, ownership checked |
| PATCH | `/ai/career_roadmaps/{id}/milestones/{milestone_id}` | `completed`; marks/unmarks required checklist items together |
| DELETE | `/ai/career_roadmaps/{id}` | Deletes one roadmap and its progress |
| GET | `/ai/resume_feedback/history?analysis_id=` | Saved feedback generations for an owned analysis, newest first |
| GET | `/ai/resume_feedback/saved/{analysis_id}` | Latest saved feedback; does not call Gemini |
| PATCH | `/ai/resume_feedback/saved/{id}/recommendations/{item_id}` | `completed`; saves recommendation progress |

Successful feedback and roadmap generations are stored against the signed-in user and analysis. Each generation is retained separately; a failed regeneration does not replace previous results. Checklist IDs are generated once and stored with the validated content. Account, analysis, and resume deletions cascade to these records. Migration `0004` adds the saved-artifact table; inspect the target database revision and back it up before applying migrations.

## Stateless endpoints (kept for compatibility)

| Method | Path | Who | Notes |
|---|---|---|---|
| POST | `/upload_resume?enable_ocr=` | any signed-in user | Parse a PDF without storing it (used by recruiter screening) |
| POST | `/analyze_resume` | any signed-in user | Analysis of posted text, not stored. `enable_llm=true` → 400 `llm_extraction_not_allowed` |
| POST | `/rank_candidates` | recruiter | ≤ 50 candidate texts vs one JD; deterministic tie-break returned as `tie_break` |
| POST | `/resume_feedback`, `/career_roadmap` | candidate + consent | Legacy; the React app uses `/ai/*` |

## Other error codes

`validation_error` (422, field locations and messages only — submitted values are not echoed), `request_too_large` (413), `csrf_header_missing` (403), `empty_text`, `resume_not_found`, `resume_version_not_found`, `analysis_not_found`, `file_missing`, `unknown_purpose`, `internal_error`.

## Phase 4 additions (candidate)

| Method | Path | Notes |
|---|---|---|
| PATCH | `/auth/me` | `display_name?`, `target_role?` (candidates), `organization?` (recruiters). `""` clears an optional field. 400 `field_not_allowed` for the other role's field |
| POST | `/auth/password` | `current_password, new_password`. Signs out every other session. 401 `invalid_credentials`, 400 `weak_password` |
| GET | `/auth/me/export` | JSON download of the account's data (candidates: profile, resumes + versions + extracted text, analyses, consent log; recruiters: jobs with scores, no resume text) |
| PATCH | `/resumes/{id}` | `display_name` |
| GET | `/analyses/compare?first=&second=` | Score deltas (older analysis first), skills added/removed, missing skills of each, `same_job`, `comparable`, `warnings` (different scoring/extractor version or job). 400 `same_analysis`; 404 for another user's analysis |

`top_jobs[]` items now also carry `matched_skills`, `missing_skills` and `match_explanation` (absent in analyses saved before Phase 4).

## Phase 5: recruiter (role recruiter; another recruiter's ids → 404)

| Method | Path | Body / notes |
|---|---|---|
| POST | `/jobs/parse` | `description, title?` → suggested `required_skills`, `preferred_skills`, `responsibilities`, `min/max_experience_years` (+ `experience_evidence`), `education`, `work_mode`, `location`, `role_level`, `notes`, `parser_version`. Nothing is saved |
| POST | `/jobs` | `title`, `description?`, `required_skills?`, `preferred_skills?`, `responsibilities?`, `min/max_experience_years?`, `role_level?`, `location?`, `work_mode?` (onsite/hybrid/remote), `organization?`, `status` (draft/open), `extraction?`. Errors: `job_requirements_missing`, `invalid_experience_range`, `skill_required_and_preferred`, `validation_error` |
| GET | `/jobs?status=` | Own jobs with candidate/parsed/failed/stale counts |
| GET / PATCH / DELETE | `/jobs/{id}` | PATCH on a closed job → 409 `job_closed`. Changing title/description/skills bumps `requirements_version` |
| POST | `/jobs/{id}/status` | `status` ∈ draft/open/paused/closed |
| POST | `/jobs/{id}/candidates?enable_ocr=` | multipart `files` (≤ `MAX_BATCH_FILES`=20; job total ≤ `MAX_JOB_CANDIDATES`=200). Response lists every file: `parsed`, `failed` (+ `error_code`, same codes as resume upload) or `duplicate`. Errors: `batch_too_large`, `job_candidate_limit`, `job_closed` |
| POST | `/jobs/{id}/candidates/{cid}/retry` | multipart `file`; failed rows only (409 `candidate_not_failed`) |
| POST | `/jobs/{id}/rescore` | Re-score parsed candidates against current requirements |
| GET | `/jobs/{id}/candidates` | Ranked parsed candidates, then failed files (`rank` null); `tie_break`, `note`, per-row `stale` |
| GET / DELETE | `/jobs/{id}/candidates/{cid}` | Detail includes extracted text, metadata and full score result |
| GET | `/jobs/{id}/compare?ids=a,b[,c,d]` | 2–4 parsed candidates; required/preferred coverage per skill (`matched`/`partial`/`missing`); warnings for mixed scoring versions or stale scores. Errors: `invalid_comparison_size`, `candidate_not_parsed` |
| GET | `/jobs/{id}/analytics` | Counts, score distribution (20-point buckets), average/median (null when no data), required-skill coverage, common matched/missing skills, failure reasons, sample-size note |
| GET | `/jobs/{id}/export.csv` | Job context rows, one row per candidate, column definitions; formula-injection safe; audited |
| GET | `/screenings` | Own screening batches across jobs, newest first |

## Phase 6: optional AI

| Method | Path | Notes |
|---|---|---|
| GET | `/consents` | Now also `needs_review` (agreed to an older notice), `data_sent[]`, `data_not_sent[]` |
| GET | `/consents/history` | Every decision, newest first |
| POST | `/ai/resume_feedback` | `analysis_id` → `feedback` (text), `suggestions`, `structured` {`overall_summary`, `sections[]` (area, title, assessment, `evidence[]` {quote, verified}, suggestions, confidence), `missing_evidence`, `top_suggestions`, `uncertainties`, `unverified_evidence_count`}, `model`, `prompt_version`, `generated_at` |
| POST | `/ai/career_roadmap` | `analysis_id, target_role?, experience_level?` (beginner/intermediate/advanced), `learning_goals?` (≤500) → `roadmap` (text), `structured` {goal, summary, `steps[]` (order, skill, why_it_matters, learning_sequence, practice_activity, estimated_effort, completion_criteria, already_in_resume), notes}. Target role defaults to the profile's target role |

AI error codes: 403 `consent_required`, 429 `ai_daily_limit`, 503 `ai_not_configured`, 503 `ai_rate_limited`, 504 `ai_timeout`, 502 `ai_unavailable`, 502 `ai_output_invalid`.
