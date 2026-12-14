# TalentSync portfolio showcase brief

This page is a reusable, evidence-bounded presentation brief. The [root README](../README.md) is the public project overview; [Architecture](ARCHITECTURE.md) and the frozen evaluation reports contain technical detail and methodology. Deployment observations below are owner-reported, not a cloud-provider attestation.

## Project title and descriptions

**TalentSync — An Explainable AI Recruitment & Career Intelligence Platform**

**One line:** A deployed, two-sided recruitment and career-development workspace that combines evidence-backed resume analysis, semantic job discovery, recruiter screening, and consent-gated AI career guidance.

**50-word description (50 words):**

> TalentSync is a recruitment and career-intelligence platform for candidates and recruiters. It combines evidence-backed resume parsing, deterministic skill extraction, explainable ATS scoring, semantic job discovery, batch screening, and consent-gated Gemini coaching. A React and TypeScript frontend connects to a FastAPI and PostgreSQL backend with FAISS retrieval, CI, and accessibility-tested journeys.

**100-word technical description (100 words):**

> TalentSync is a deployed, two-sided recruitment and career-development full-stack application built with React, TypeScript, Vite, FastAPI, PostgreSQL, SQLAlchemy, and Alembic. PDFs use three text parsers and bounded EasyOCR for low-quality text. Deterministic rules extract normalized skills with evidence. A versioned ATS score exposes semantic similarity, required-skill overlap, and resume-quality components. Sentence Transformers generate normalized vectors searched exactly with FAISS IndexFlatIP; TF-IDF provides a labelled fallback. Recruiters manage jobs, batch-screen resumes, inspect ranking explanations, retry failures, rescore stale candidates, compare applicants, and export formula-safe CSV. Optional Gemini Coach and Roadmap require separate consent, validate structured output, and persist durable user progress.

## Strongest engineering differentiators

1. **Explainability at each stage:** parser/quality metadata, skill evidence and versions, score components, retrieval method, and recruiter stale-score state are surfaced rather than hiding decisions behind one number.
2. **Deterministic core with opt-in generation:** routine parsing, skill extraction, matching, scoring, screening, and progress retrieval do not need Gemini; generated coaching/roadmaps are consent-gated and validated.
3. **Native retrieval resilience:** exact FAISS cosine-equivalent search is validated and cached; a subprocess import probe protects the API process from native-library crashes, with a clearly labelled TF-IDF fallback.
4. **Two-sided product workflow:** candidate-owned history and career progress coexist with recruiter job ownership, bounded batch screening, duplicate handling, retry/rescore, comparison, analytics, and export.
5. **Privacy and authorization mechanisms in the application:** Argon2id, hashed opaque sessions, CSRF checks, explicit CORS, role and ownership enforcement, private generated-key file paths, deletion, data export, consent history, and content-minimizing logs.
6. **Measured engineering evidence:** synthetic owner-reviewed extraction and relevance benchmarks, automated unit/integration/browser checks, PostgreSQL backup/restore tests, and owner-observed deployed smoke tests are reported as distinct evidence types.

## Verified project results

| Measure | Result | Qualification |
|---|---:|---|
| Active HTTP operations | 58 business; 61 including `/`, `/health`, `/ready` | Generated OpenAPI count after Google OIDC routes; five compatibility paths excluded |
| Persistent data | 14 application tables; 5 migrations | SQLAlchemy metadata and migrations `0001`–`0005` |
| Skill vocabulary | 243 canonical entries; 316 normalization mappings | Current code vocabulary |
| Job corpus/index | 2,277 sample jobs; 384-dimension embeddings | Not live vacancies; rights/provenance need resolution |
| Extraction benchmark | Held-out micro F1 94.53%; 65/80 exact-set matches | Synthetic, owner-reviewed, taxonomy-aware, visible benchmark; not real-world accuracy |
| Retrieval quality | FAISS P@5 62.67%; production TF-IDF P@5 46.67% | 15 synthetic profiles and 248 owner-reviewed relevance judgments; shared-clean TF-IDF has stronger NDCG in the report |
| Retrieval latency | 32.997 ms warm P95 vs 796.127 ms for production TF-IDF | Local retrieval-only benchmark, 300 timed calls/system; no cloud/concurrency claim |
| Historical Linux CI | Backend 272 passed / 4 skipped; frontend 44 passed | Run `48962789130`; four skipped tests are opt-in live Gemini checks |
| Historical coverage | Backend 90.51% line / 76.67% branch; frontend 46.94% line / 43.22% branch | Historical Linux report; not coverage from latest deployment commit |
| Historical browser quality | 46 journey checkpoints; 68 checks across 28 page views; 0 axe violations | Distinct checkpoint/check counting; no manual screen-reader certification |
| Deployed smoke observations | 8 manual workflows passed; persistence/hash check passed; 0.579 s warm analysis observed | Owner-reported individual smoke tests, not service-level or capacity measurements |

Do not report test pass rates as AI accuracy. The latest deployment-branch workflows passed, but exact reports from that run were not available in the working copy during the documentation pass; see the [engineering log](ENGINEERING_LOG.md#2026-12-14--owner-reported-cloud-deployment-and-manual-acceptance).

## Reproducible codebase size

Counted at deployment-branch base commit `8d33ec381b01e196b68c001fffe5acb451356993` using **tracked text files** only. `splitlines()` counts physical lines; nonblank counts exclude whitespace-only lines and include comments. The application-source selection includes `.py`, `.ts`, `.tsx`, `.js`, `.jsx`, and `.css` in `backend/`, `frontend/src/` (excluding tests), `matching/`, `preprocessing/`, `pdf_parser/`, `retrieval/`, and `utils/`. It excludes configuration and lockfiles, docs, data, notebooks, generated outputs, caches, node_modules, virtual environments, and vendored code. The Markdown line count is the baseline documentation present at that commit; the documentation-only files in this showcase pass are not part of that baseline.

| Category | Tracked files | Nonblank lines (comments included) | Physical lines (blank lines included) |
|---|---:|---:|---:|
| Backend Python | 30 | 4,724 | 5,655 |
| Frontend TypeScript/TSX | 68 | 6,206 | 6,750 |
| Frontend CSS | 6 | 731 | 767 |
| Other application modules (matching, preprocessing, PDF, retrieval, utilities) | 29 | 2,806 | 3,588 |
| **Application source total** | **133** | **14,467** | **16,760** |
| Test sources (backend, frontend, browser scripts) | 37 | 4,891 | 5,861 |
| **Application source + tests** | **170** | **19,358** | **22,621** |
| Markdown documentation (root, docs, evaluation reports, module guides) | 30 | 4,162 | 5,528 |

Reproduce from the repository root in PowerShell with the project Python interpreter; this is read-only and counts only tracked paths:

```powershell
$code = @'
import pathlib, subprocess
files = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
files = [pathlib.Path(f) for f in files if f]
source_dirs = {"backend", "matching", "preprocessing", "pdf_parser", "retrieval", "utils"}
source_exts = {".py", ".ts", ".tsx", ".js", ".jsx", ".css"}
def source(p):
    parts = p.parts
    if parts[0] in source_dirs:
        return p.suffix in source_exts
    if parts[0] == "frontend" and len(parts) > 1 and parts[1] == "src":
        return p.suffix in source_exts and not any(x in p.as_posix() for x in ("/__tests__/", ".test.", ".spec.", "/test/"))
    return False
def test(p):
    s = p.as_posix()
    return (s.startswith("tests/") and p.suffix == ".py") or (s.startswith("frontend/src/") and p.suffix in {".ts", ".tsx"} and any(x in s for x in ("/__tests__/", ".test.", ".spec.", "/test/"))) or (s.startswith("e2e/") and p.suffix in {".js", ".cjs", ".mjs", ".ts"})
def count(paths, committed=False):
    lines = [(subprocess.check_output(["git", "show", f"HEAD:{p.as_posix()}"]).decode("utf-8").splitlines() if committed else p.read_text(encoding="utf-8").splitlines()) for p in paths]
    return len(paths), sum(map(len, lines)), sum(sum(bool(x.strip()) for x in f) for f in lines)
app = [p for p in files if source(p)]
tests = [p for p in files if test(p)]
docs = [p for p in files if p.suffix.lower() == ".md"]
print("application files, physical, nonblank:", count(app))
print("test files, physical, nonblank:", count(tests))
print("markdown baseline files, physical, nonblank:", count(docs, committed=True))
'@
$code | .\.venv\Scripts\python.exe -
```

## Authentic screenshots to capture

No actual product screenshots are currently included in the repository. The existing hero image and brand PNGs are visual assets, not application screenshots; the README intentionally contains no broken screenshot placeholders. Capture only from the deployed product using synthetic names, resumes, jobs, and accounts. Remove visible email addresses, session/browser data, provider error detail, and private URLs before publishing.

### README priority

1. Candidate analysis showing the ATS component breakdown and evidence-backed skills (highest-value single screenshot).
2. Job recommendation list with retrieval source/method and skill gaps.
3. Recruiter candidate ranking with required-skill evidence and comparison.
4. Career Roadmap showing a synthetic goal and persisted checklist progress.

Use a consistent desktop viewport and the same synthetic scenario where possible; crop browser chrome and keep text legible. Prefer two or three real screenshots over a large gallery.

### Six-slide LinkedIn carousel sequence

1. **Product:** landing page and the candidate/recruiter two-workspace concept.
2. **Explainability:** resume analysis, score components, and skill evidence.
3. **Discovery:** semantic job recommendations and skill gaps.
4. **Career development:** consent-aware Coach/Roadmap result with synthetic content.
5. **Recruiter flow:** job screening, ranked candidate table, and side-by-side comparison.
6. **Engineering:** a clean system diagram plus one concise metric/methodology note; do not use screenshots containing secrets, real resumes, or production records.

Also capture candidate dashboard, Coach, recruiter overview, and CSV export only if the views add distinct information. CSV screenshots should use synthetic data and avoid exposing raw identifiers.

## Release and attribution status

The product is deployed and owner-manually tested, but this document does not certify the infrastructure, public launch, legal compliance, uptime, or capacity. The project has no repository license file. Resume and job corpus redistribution rights are not established by the current primary-source evidence; consult the README and [threat model](THREAT_MODEL.md) before public redistribution or unrestricted onboarding. No genuine-user adoption claim is supported by the current verified metrics.

**Maintainer:** [@MeghnaTomar17](https://github.com/MeghnaTomar17) · **Repository:** [TalentSync on GitHub](https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform) · **Frontend:** [talentsync.meghnatomar.live](https://talentsync.meghnatomar.live) · **API health:** [api.talentsync.meghnatomar.live/health](https://api.talentsync.meghnatomar.live/health)
