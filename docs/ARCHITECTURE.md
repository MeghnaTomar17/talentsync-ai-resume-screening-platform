# TalentSync system architecture

This document describes the current React + FastAPI product. Source code is authoritative where older module READMEs or historical audit snapshots differ. Cloud facts in [Deployment](DEPLOYMENT.md#deployed-environment-owner-reported) are owner-reported and are marked separately from repository-verifiable behavior.

## System at a glance

```mermaid
flowchart LR
    Candidate[Candidate browser]
    Recruiter[Recruiter browser]
    Vercel[Vercel static React application]
    Edge[HTTPS and Caddy reverse proxy]
    API[FastAPI routers and services]
    DB[(Neon PostgreSQL)]
    Files[(Private resume storage volume)]
    Cache[(Model and NLTK cache volume)]
    Logs[(Rotated application logs)]
    Index[(FAISS index and job metadata)]
    Model[Sentence Transformers CPU model]
    Gemini[Optional Gemini API]

    Candidate --> Vercel
    Recruiter --> Vercel
    Browser -->|credentialed HTTPS API, CSRF header| Edge
    Edge --> API
    API --> DB
    API --> Files
    API --> Logs
    API --> Cache
    API --> Index
    API --> Model
    API -. consented Coach/Roadmap request .-> Gemini
```

The candidate and recruiter interfaces are separate role-aware areas of the same React application. The browser calls FastAPI with an opaque session cookie and `X-Requested-With` header. FastAPI routes delegate to services, and SQLAlchemy/Alembic provide relational persistence. The shipped sample-job index is local to the API image; uploaded resume PDFs are held in private storage rather than served from the frontend.

## Production deployment topology

```mermaid
flowchart LR
    Browser[Browser]
    DNS[Cloudflare DNS]
    Vercel[Vercel React/Vite frontend\ntalentsync.meghnatomar.live]
    Azure[Azure VM\nUbuntu 24.04 LTS\nStandard_B2als_v2\n2 vCPU / 4 GiB]
    Caddy[Caddy 2.10\nports 80 / 443\nLet's Encrypt TLS]
    API[FastAPI container\nUvicorn: one worker\nCPU NLP and retrieval]
    PG[(Neon PostgreSQL\nSingapore region)]
    Volumes[(Docker named volumes\nPDFs · model/NLTK cache\nlogs · local backups)]
    Jobs[(2,277-job corpus\n384-dim FAISS index)]
    Gemini[Gemini API\noptional, consent-gated]

    Browser --> Vercel
    Browser -->|HTTPS API| Caddy
    DNS -. resolves frontend hostname .-> Vercel
    DNS -. resolves API hostname .-> Azure
    Azure --> Caddy
    Caddy -->|private Compose network| API
    API --> PG
    API --> Volumes
    API --> Jobs
    API -. optional provider call .-> Gemini
```

**Deployment facts from the owner, 2026-12-14:** frontend at [talentsync.meghnatomar.live](https://talentsync.meghnatomar.live); API at [api.talentsync.meghnatomar.live](https://api.talentsync.meghnatomar.live/health); Cloudflare DNS; Vercel frontend; Azure Ubuntu 24.04 LTS VM, `Standard_B2als_v2` (2 vCPU, 4 GiB); owner-reported region label “India South Central”; Docker Compose and Caddy with Let's Encrypt; Neon managed PostgreSQL in Singapore; `gemini-2.5-flash` configured; Sentence Transformers CPU inference and FAISS retrieval. The exact Azure portal region identifier was not independently inspected, so retain the supplied label as an owner report rather than inferring an Azure canonical region name.

Repository evidence in `compose.production.yaml`, `deploy/Caddyfile`, `.env.production.example`, and the frontend configuration confirms a one-worker API container, private API port on a Compose network, named storage/model/log/backup/Caddy volumes, explicit browser CORS origin, and the environment wiring. The code does not independently prove that each cloud resource, DNS record, TLS certificate, or secret is configured as described. Named volumes survive container replacement; they do not substitute for encrypted off-host backups or prove VM-loss recovery.

## Candidate resume processing

```mermaid
flowchart TD
    Upload[Authenticated PDF upload]
    Inspect[Signature, size, encryption, and page validation]
    Temp[Generated temporary filename]
    Parsers[PyMuPDF → pdfplumber → pypdf]
    Quality[Heuristic extraction-quality selection]
    OCR{Best text score below 50\nand OCR enabled?}
    EasyOCR[Bounded EasyOCR fallback]
    Keep[Select best extraction and report parser metadata]
    Skill[Deterministic vocabulary/rule extraction\nfrom original extracted text]
    Clean[NLTK cleaning for semantic matching\n(stopwords + WordNet when available)]
    Score[Explainable analysis components]
    Persist[(Resume version, file, analysis, skill evidence)]

    Upload --> Inspect --> Temp --> Parsers --> Quality --> OCR
    OCR -->|yes| EasyOCR --> Keep
    OCR -->|no| Keep
    Keep --> Skill
    Keep --> Clean
    Skill --> Score
    Clean --> Score
    Score --> Persist
```

The parser pipeline tries three text parsers in order, evaluates their outputs, and invokes EasyOCR only when the best heuristic quality score is below 50 and OCR is enabled. File size and page limits, OCR page caps, rendering bounds, and a time budget constrain the work. The quality indicator is a heuristic, not a calibrated probability; image recognition and multi-column reading can be imperfect. Temporary upload copies are removed after parsing; a successful version stores a private generated-key file and parsed metadata.

### Skill extraction and normalization

```mermaid
flowchart LR
    Text[Original extracted resume text]
    Rules[Boundary/context-aware extraction rules]
    Mentions[Matched surface forms and evidence spans]
    Alias[Case and context-aware normalization]
    Taxonomy[243 canonical skills\n316 surface mappings]
    Result[Categorized skill details\nmethod, evidence, section, mentions]
    Version[Extractor and vocabulary version IDs]
    Text --> Rules --> Mentions --> Alias --> Taxonomy --> Result --> Version
```

The production path is deterministic and local: controlled vocabulary plus rule matching produces candidate skill mentions, context-aware rules reduce ambiguous matches, and aliases map to canonical terms. The result retains evidence, extraction method and version metadata for explanation and evaluation. Although a legacy module has an optional Gemini path, the product analysis service rejects LLM skill extraction because it would send full resume text without a purpose-specific consent flow. The reported Phase 2A evaluation therefore measures deterministic production extraction, not an LLM.

## Semantic retrieval and ATS scoring

```mermaid
flowchart TD
    Resume[Cleaned resume text]
    Encoder[Sentence Transformer\nall-MiniLM-L6-v2]
    Normalize[L2-normalize query vector]
    FAISS[FAISS IndexFlatIP\nexact inner-product search]
    Jobs[2,277 sample jobs\n384 dimensions]
    Fallback{FAISS probe/index usable?}
    TFIDF[TF-IDF fallback over jobs.csv]
    Matches[Top sample-job recommendations\nmethod recorded on results]
    JD[Provided or recruiter job description]
    Similarity[Embedding cosine, or TF-IDF fallback]
    Skills[Required-skill coverage]
    Quality[Resume-quality heuristic]
    Final[Score breakdown and explanation]
    Resume --> Encoder --> Normalize --> Fallback
    Jobs --> FAISS
    Fallback -->|yes| FAISS --> Matches
    Fallback -->|no| TFIDF --> Matches
    Resume --> Similarity
    JD --> Similarity
    Similarity --> Final
    Skills --> Final
    Quality --> Final
```

For the sample corpus, job vectors are normalized and `IndexFlatIP` inner product is cosine similarity. This is exact search with query work O(Nd), not approximate sublinear search. The index and metadata are loaded/cached; startup can probe native FAISS/Sentence Transformer imports in a child process because native import crashes cannot be caught in the parent. If FAISS is unavailable or the index fails validation, the service uses TF-IDF and labels the retrieval method. Readiness reports the active mode. The TF-IDF fallback fits the vectorizer over the corpus for a query, so its benchmark latency is implementation-specific.

The versioned `ats-1.0` formula is:

```text
ATS = 0.40 × semantic similarity
    + 0.30 × required-skill overlap
    + 0.30 × resume-quality heuristic
```

Components are bounded to 0–100; skill overlap is matched required/detected skills divided by the target skill set. The quality heuristic rewards a length band and selected content-section terms. Recruiter preferred skills are shown separately and do not affect the score. ATS values are transparent compatibility heuristics, not hiring probabilities or recommendations to hire.

## Recruiter screening and ranking

```mermaid
flowchart TD
    Recruiter[Recruiter session and owned job]
    JD[Create/edit job and confirm required/preferred skills]
    Batch[Upload up to 20 PDFs per request\nmax 200 candidates per job]
    Validate[Validate each file; compute content hash]
    Duplicate{Same content already in this job?}
    Parse[Parse, retain per-file status, score against current requirements]
    Failed[Failed row with reason and retry action]
    DuplicateRow[Duplicate response; not stored twice]
    Rank[Sort ATS desc → skill overlap desc → semantic desc → candidate ID asc]
    Compare[Compare 2–4 parsed candidates]
    Analytics[Per-job counts and score/skill summaries]
    CSV[Formula-safe CSV export and audit event]
    JD --> Recruiter
    Recruiter --> Batch --> Validate
    Validate -->|invalid| Failed
    Validate -->|valid| Duplicate
    Duplicate -->|yes| DuplicateRow
    Duplicate -->|no| Parse --> Rank
    Failed -->|retry failed row| Parse
    Rank --> Compare
    Rank --> Analytics
    Rank --> CSV
```

Every recruiter resource is scoped to its owner. Job requirement edits increment a requirements version; candidate scores tagged to an older version are marked stale until rescore. A duplicate file is detected by hash within the job and is not stored twice. Batch screening is synchronous and bounded by configured limits; these caps do not establish throughput or capacity.

The recruiter can also ask `/jobs/parse` for a **rule-generated suggestion** of required/preferred skills, responsibilities, experience, education, work mode, location, and level. It saves nothing by itself; the recruiter reviews and edits fields before creating the job. If the description has no recognized required/preferred section headings, detected skills default to required with a warning. This is deterministic parsing, not Gemini inference or authoritative interpretation of the job.

## Consent-gated AI feedback and career roadmaps

```mermaid
sequenceDiagram
    actor Candidate
    participant UI as React UI
    participant API as FastAPI consent/API route
    participant DB as PostgreSQL
    participant Gemini
    Candidate->>UI: Grant purpose-specific consent and request feature
    UI->>API: Request with session cookie and CSRF header
    API->>DB: Verify consent, user, analysis ownership, and limits
    alt Resume Coach
        API->>API: Minimize text and strip contact details/links
    else Career Roadmap
        API->>API: Build prompt from skills, gaps, role, and learning inputs
    end
    API->>Gemini: JSON-schema constrained request, timeout
    Gemini-->>API: Structured JSON
    API->>API: Pydantic validation and link stripping
    API->>DB: Persist generation with stable progress IDs
    API-->>UI: Validated saved result
    UI-->>Candidate: Review suggestions and track progress
```

Consent is per purpose and checked server-side before provider calls. Coach sends minimized resume-derived text with contact details and links removed; Roadmap uses skill/gap and user goal inputs rather than the full resume. `google-genai` requests schema-constrained JSON, have a bounded timeout/retry policy, and validate responses before persistence. Invalid or failed generations do not replace prior saved generations. AI output is advisory and not used to calculate ATS scores. Provider terms, quota, and privacy implications remain operator responsibilities.

## Database entities

```mermaid
erDiagram
    USERS ||--o{ USER_SESSIONS : owns
    USERS ||--o{ RESUMES : owns
    RESUMES ||--|{ RESUME_VERSIONS : versions
    USERS ||--o{ ANALYSES : owns
    RESUME_VERSIONS ||--o{ ANALYSES : analyzed_as
    ANALYSES ||--o{ EXTRACTED_SKILLS : evidence
    USERS ||--o{ CONSENT_RECORDS : decides
    USERS ||--o{ AUDIT_EVENTS : acts
    USERS ||--o{ JOBS : owns
    JOBS ||--o{ SCREENING_BATCHES : receives
    JOBS ||--o{ SCREENING_CANDIDATES : screens
    SCREENING_BATCHES ||--o{ SCREENING_CANDIDATES : contains
    USERS ||--o{ SCREENING_CANDIDATES : owns
    USERS ||--o{ SAVED_AI_ARTIFACTS : owns
    ANALYSES ||--o{ SAVED_AI_ARTIFACTS : source
    USERS ||--o| GOOGLE_IDENTITIES : links
```

There are 14 application tables across five migrations (`0001`–`0005`). `google_oauth_pending` is short-lived first-registration state keyed by a hashed one-time token; it is intentionally not linked to a user until role selection completes. Ownership columns and cascade rules support per-account isolation/deletion. Analysis and parsed screening results retain scoring, extractor, vocabulary and retrieval provenance; AI generations retain structured payloads and progress. See [database details](DATABASE.md) for columns, retention and deletion semantics.

## Authentication and authorization flow

```mermaid
sequenceDiagram
    actor User
    participant Browser
    participant API as FastAPI middleware and dependencies
    participant DB as PostgreSQL
    User->>Browser: Register or sign in
    Browser->>API: HTTPS request with credentials
    API->>DB: Verify Argon2id hash / create session row
    Note over API,DB: Random 256-bit token; only SHA-256 token hash stored
    API-->>Browser: HttpOnly, SameSite=Lax cookie (Secure in production)
    Browser->>API: Mutating request + cookie + X-Requested-With
    API->>API: Explicit CORS, CSRF header, body bound, security headers
    API->>DB: Resolve active session, check role and owner-filtered resource
    alt authorized
        API-->>Browser: JSON response with X-Request-ID
    else unauthorized or not owner
        API-->>Browser: 401, 403, or non-enumerating 404
    end
```

## Google OpenID Connect flow (optional)

```mermaid
sequenceDiagram
    actor User
    participant Browser
    participant API as FastAPI
    participant Google
    participant DB as PostgreSQL
    User->>Browser: Select Continue with Google
    Browser->>API: GET /auth/google/start
    API->>API: Authlib creates state, nonce, S256 PKCE
    API-->>Browser: 302 with short-lived signed HttpOnly state cookie
    Browser->>Google: HTTPS authorization-code request (openid email profile)
    Google-->>Browser: Redirect with code and state
    Browser->>API: GET /auth/google/callback
    API->>API: Validate state; exchange code server-side; verify signature, iss, aud, exp, nonce
    API->>API: Require email_verified and stable sub
    API->>DB: Resolve existing Google subject
    alt Returning identity
        DB-->>API: Existing account and role
        API->>DB: Create ordinary hashed-token TalentSync session
        API-->>Browser: Redirect to frontend callback
    else New identity and email is unused
        API->>DB: Save short-lived pending identity and token hash
        API-->>Browser: Set HttpOnly one-time onboarding cookie
        User->>Browser: Select Candidate or Recruiter
        Browser->>API: POST /auth/google/complete + CSRF header
        API->>DB: Create account with null password hash and unique subject mapping
        API->>DB: Create ordinary TalentSync session
        API-->>Browser: User record (never provider tokens)
    else Email belongs to a password account
        API-->>Browser: Return safe error; require password sign-in and explicit link action
    end
```

The provider tokens are held only during callback processing and are not retained. Authlib handles the OAuth state, PKCE verifier, OIDC nonce, ID-token signature and standard claim checks. TalentSync additionally requires Google `email_verified=true`, maps by stable `sub`, rejects email-only linking, and checks the fixed frontend redirect origin. Explicit linking begins only from an authenticated password account after current-password verification; the callback must return to that account's same active session. Google-only account deletion requires a newly created Google session (five-minute window); those accounts have no fabricated password hash.

The server—not hidden frontend controls—enforces candidate/recruiter roles and object ownership. Other users' object IDs are returned as 404 to reduce ID probing. CSRF uses a required custom header plus explicit credentialed CORS origins and SameSite cookies. In-process rate limits are not shared between workers, so the configured deployment uses one Uvicorn worker. Request logs use request IDs and omit resume content, tokens, prompts and provider responses.

## Engineering decisions and trade-offs

These are implementation-supported explanations, with some rationale stated as retrospective interpretation rather than a recorded original decision:

| Choice | Engineering value | Trade-off / limit |
|---|---|---|
| Deterministic NLP for production skill extraction | Repeatable results, evidence spans, no provider dependency or resume-text transfer for extraction | Taxonomy and rules can miss context or trigger false positives; needs contextual evaluation and careful updates |
| Semantic embeddings for job discovery | Captures related wording beyond exact token overlap; relevance benchmark improved P@5 over the current TF-IDF fallback | Small synthetic review set; shared-clean TF-IDF was competitive on NDCG; model inference has cold-start and memory cost |
| Exact FAISS `IndexFlatIP` | Simple, reproducible cosine-equivalent ranking and index consistency for the current 2,277-job corpus | O(Nd) query work; a larger corpus requires fresh profiling before changing index type |
| TF-IDF fallback | Keeps job discovery available when native FAISS/index initialization is unavailable; result labels expose fallback mode | Different retrieval behavior and slower current implementation; not equivalent to semantic retrieval |
| Three text parsers plus bounded OCR | Handles varied text PDFs while delaying costly OCR until text quality is low | Quality scores are heuristics; OCR can misread text and resource caps may yield partial extraction |
| Evidence-backed skills and decomposed ATS score | Lets users inspect detected evidence, missing skills and weighted components rather than an opaque hiring prediction | Weights and quality heuristics are product choices, not validated hiring outcomes |
| PostgreSQL with SQLAlchemy/Alembic | Relational ownership, transactions, migrations, and queryable persisted history | Operator must manage migrations, backups, retention, and managed-database access |
| Separate candidate and recruiter workspaces | Distinct roles, APIs and owner-scoped records support each side of the workflow | Requires consistent server-side authorization for every object operation |
| Schema-validated Gemini output | Constrains responses and validates before saving; provider errors leave deterministic analysis usable | Provider output remains fallible, quota-bound, and not a verified fact |
| CPU inference and container deployment | Runs without GPU and packages API/model code consistently for this small deployment | The 4 GiB VM is constrained; observed smoke-test memory is not a capacity profile |
| Independent Vercel and Azure hosting | Static UI and API can be released separately and the browser/API domains configured explicitly | Cross-service CORS/cookies/DNS/TLS become operational concerns; Vercel plan terms and quotas apply |

## Source navigation

- [API routes and contracts](API.md)
- [Database schema](DATABASE.md)
- [Security and privacy](SECURITY_PRIVACY.md) · [Threat model](THREAT_MODEL.md)
- PDF parsing: `backend/services/resume_service.py`, `pdf_parser/pdf_inspector.py`, `pdf_parser/extraction_pipeline.py`, `pdf_parser/quality_evaluator.py`, `pdf_parser/ocr_parser.py`
- Skill and job-description parsing: `backend/services/analysis_service.py`, `preprocessing/regex_skill_extractor.py`, `preprocessing/skill_normalizer.py`, `preprocessing/jd_parser.py`
- ATS and retrieval: `matching/ats_scorer.py`, `utils/explainability.py`, `backend/services/retrieval_service.py`, `retrieval/faiss_retriever.py`, `matching/semantic_matcher.py`
- Recruiter and persistence: `backend/routers/jobs.py`, `backend/db/models.py`, `migrations/versions/`
- AI and authorization: `backend/routers/consents.py`, `backend/services/gemini_client.py`, `backend/services/feedback_service.py`, `backend/services/roadmap_service.py`, `backend/auth.py`, `backend/core/security.py`
- [PDF parser implementation notes](../pdf_parser/README.md) · [Skill extraction notes](../preprocessing/README.md) · [Retrieval notes](../retrieval/README.md)
- [Phase 2A skill benchmark](../evaluation_results/phase2a/skill_extraction_benchmark.md)
- [Phase 2B retrieval results](../evaluation_results/phase2b/PHASE2B_FULL_RESULTS.md)
- [Deployment and owner-observed smoke results](DEPLOYMENT.md)
