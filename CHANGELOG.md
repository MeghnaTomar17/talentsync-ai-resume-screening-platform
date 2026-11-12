# Changelog

## Unreleased — spec Phases 1–3 (2026-11-12)

### Added
- Accounts for candidates and recruiters: registration, sign-in, sign-out, sign-out everywhere, account deletion.
- Saved resumes with versions, private file storage, extracted-text review and PDF download.
- Saved, immutable analyses with history; each records the resume version and scoring/extractor/vocabulary versions.
- Consent screen for each optional Gemini feature (Coach, Roadmap); consent can be withdrawn in Account & Privacy.
- Evidence for every extracted skill (where it was found and a snippet).
- Upload checks with clear messages: not a PDF, too large, too many pages, password-protected, damaged, no text / scanned.
- Extraction warnings and recommendations (scanned pages, OCR used, multi-column layout, very little text).
- `/ready` endpoint describing database, retrieval and AI configuration.

### Changed
- Fewer wrong skills from ordinary words and company names (e.g. Oracle, Shell, Spark, Excel, transformers, "5 ml"); "Spring" is no longer reported as Spring Boot; "Go" is found in sentences such as "services in Go".
- Job recommendations are labelled as sample data; the analysis says when keyword matching replaced semantic matching.
- Ranking ties are ordered deterministically.
- Coach and Roadmap no longer call Gemini when the page opens; they run only on request, after consent.
- `/health` is now a liveness check only.

### Removed
- Browser `sessionStorage` as the store for resume text and analysis results.
- `temp_resume.pdf` from version control (it is still in older commits).

### Security
- Session cookie (HttpOnly, SameSite=Lax), Argon2id password hashes, CSRF header requirement, explicit CORS origins, per-user/IP rate limits, server-side role and ownership checks, no resume text or file names in logs or error responses.
