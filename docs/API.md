# API

Base URL (local): `http://localhost:8000`. Interactive schema: `/docs` (OpenAPI, generated from the code).

## Conventions

- Every response uses one envelope:
  `{"success": bool, "message": str, "data": ..., "error_code": str|null, "timestamp": ..., "processing_time": float}`
- Failures carry a stable `error_code` (below) and a plain-language `message`; no tracebacks.
- Authentication: HttpOnly session cookie set by `/auth/register` or `/auth/login`. Browsers send it automatically (`withCredentials`).
- POST/PUT/PATCH/DELETE must send `X-Requested-With: XMLHttpRequest` (else 403 `csrf_header_missing`).
- Another user's resource → 404. Wrong role → 403 `wrong_role`. Not signed in → 401 `not_authenticated` (`session_expired`, `session_revoked`, `account_inactive`).

## Operations (public)

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | Liveness only (`status: alive`) |
| GET | `/ready?check=false\|true` | Database (connection + migration revision), retrieval (FAISS probe, index validation, active mode), Gemini configured, extractor versions. `status`: ready / degraded (TF-IDF fallback) / unknown (not checked yet) / not_ready |
| GET | `/` | API information |

## Authentication

| Method | Path | Body | Notes |
|---|---|---|---|
| POST | `/auth/register` | `email, password (10–128), display_name, role (candidate\|recruiter), organization?` | 201 + session cookie. 409 `email_taken`, 400 `weak_password`, 422 validation |
| POST | `/auth/login` | `email, password` | 401 `invalid_credentials` (same for unknown email); 429 `rate_limited` |
| POST | `/auth/logout` | — | Revokes the current session |
| POST | `/auth/logout_all` | — | Revokes all sessions of the user |
| GET | `/auth/me` | — | Current user |
| DELETE | `/auth/me` | `password` | Deletes account and all data |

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

## Stateless endpoints (kept for compatibility)

| Method | Path | Who | Notes |
|---|---|---|---|
| POST | `/upload_resume?enable_ocr=` | any signed-in user | Parse a PDF without storing it (used by recruiter screening) |
| POST | `/analyze_resume` | any signed-in user | Analysis of posted text, not stored. `enable_llm=true` → 400 `llm_extraction_not_allowed` |
| POST | `/rank_candidates` | recruiter | ≤ 50 candidate texts vs one JD; deterministic tie-break returned as `tie_break` |
| POST | `/resume_feedback`, `/career_roadmap` | candidate + consent | Legacy; the React app uses `/ai/*` |

## Other error codes

`validation_error` (422, field locations and messages only — submitted values are not echoed), `empty_text`, `resume_not_found`, `resume_version_not_found`, `analysis_not_found`, `file_missing`, `unknown_purpose`, `internal_error`.
