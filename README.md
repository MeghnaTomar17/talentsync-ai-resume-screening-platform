# TalentSync AI

## AI-Powered Resume Screening, Career Intelligence & Skill Gap Analysis Platform

TalentSync AI is an end-to-end AI-powered hiring intelligence platform that automates resume screening, semantic candidate-job matching, ATS-style evaluation, skill gap detection, and personalized career guidance.

Unlike traditional resume checkers that rely solely on keyword matching, TalentSync leverages Natural Language Processing (NLP), Sentence Embeddings, Explainable AI, and Large Language Models (LLMs) to provide recruiter-grade resume analysis and actionable career recommendations.

---

# Key Features

### Resume Analysis

* PDF Resume Parsing using `pdfplumber`
* Advanced NLP Preprocessing Pipeline
* Resume Text Cleaning & Normalization
* Automated Skill Extraction
* Resume Quality Assessment
* ATS Compatibility Analysis
* Resume Type Detection (ATS-Friendly, Modern, Canva-Style, Graphic Heavy)

### Semantic Matching Engine

* Sentence Transformer Embeddings
* Semantic Resume-Job Matching
* Embedding-Based Similarity Search
* Top Job Recommendation System
* Job Ranking & Relevance Scoring

### ATS Intelligence

* Weighted ATS Scoring System
* Skill Gap Analysis
* Matched Skills Detection
* Missing Skills Identification
* Resume Improvement Suggestions

### Explainable AI Layer

* Transparent ATS Scoring
* Resume Quality Warnings
* Extraction Quality Analysis
* ATS Compatibility Insights
* Actionable Recommendations

### LLM-Powered Career Intelligence

Powered by Google Gemini

* AI Resume Coach
* Resume Strength Analysis
* Resume Weakness Analysis
* ATS Improvement Suggestions
* Learning Recommendations
* Project Recommendations
* Certification Recommendations
* Interview Readiness Assessment
* Hiring Recommendation

### Career Growth Features

* Personalized Skill Gap Analysis
* AI Career Roadmap Generator
* 30-Day Learning Plan
* Weekly Skill Development Guidance
* Career Growth Recommendations

### Interactive Dashboard

Built with React (canonical UI, `frontend/`); the earlier Streamlit dashboard (`app/`) is kept as a legacy demo

* PDF Resume Upload
* Real-Time Analysis
* Progress Tracking
* Interactive Visualizations
* Resume Insights Dashboard
* Career Guidance Dashboard

---

# AI & NLP Techniques Used

## Classical NLP

* Text Cleaning
* Regex Normalization
* Tokenization
* Stopword Removal
* Lemmatization
* TF-IDF Vectorization
* Cosine Similarity

## Semantic AI

* Sentence Embeddings
* Semantic Similarity Search
* Embedding-Based Retrieval
* Candidate-Job Matching
* Context-Aware Ranking

## Explainable AI

* ATS Score Decomposition
* Skill Gap Detection
* Matched vs Missing Skills Analysis
* Resume Quality Assessment

## Generative AI

* Prompt Engineering
* Gemini 2.5 Flash Integration
* Career Guidance Generation
* Resume Feedback Generation
* Learning Roadmap Generation

---

# Tech Stack

## Programming Language

* Python

## AI / NLP Libraries

* NLTK
* Sentence Transformers
* Hugging Face Transformers
* Scikit-Learn
* Google Generative AI

## Data Processing

* Pandas
* NumPy

## Visualization

* Matplotlib

## Parsing & Utilities

* pdfplumber
* BeautifulSoup
* Regex
* python-dotenv

## Backend

* FastAPI (`backend/`)
* FAISS (`faiss-cpu`) vector search

## Frontend

* React + TypeScript + Vite (`frontend/`)
* Streamlit (legacy demo, `app/`)

## Development Tools

* VS Code
* Jupyter Notebook
* Git
* GitHub

---

# Project Architecture

```text
Resume PDF
      ↓
PDF Parsing
      ↓
NLP Cleaning
      ↓
Skill Extraction
      ↓
Resume Quality Analysis
      ↓
ATS Compatibility Detection
      ↓
Sentence Embeddings
      ↓
Semantic Matching
      ↓
Job Recommendation Engine
      ↓
ATS Scoring Engine
      ↓
Explainable AI Layer
      ↓
Gemini Resume Coach
      ↓
Career Roadmap Generator
      ↓
Interactive Dashboard
```

---

# Project Structure

```bash
TalentSyncAI/
│
├── app/
│   └── streamlit_app.py
│
├── datasets/
│   ├── jobs.csv
│   └── resumes.csv
│
├── matching/
│   ├── semantic_matcher.py
│   ├── ats_scorer.py
│
├── pdf_parser/
│   └── pdf_reader.py
│
├── preprocessing/
│   ├── text_cleaner.py
│   ├── skill_extractor.py
│
├── utils/
│   ├── explainability.py
│   ├── extraction_quality.py
│   ├── llm_feedback.py
│   └── career_roadmap.py
│
├── notebooks/
│   ├── preprocessing_pipeline.ipynb
│   ├── pdf_resume_parser.ipynb
│
├── outputs/
├── visuals/
├── sample_resume/
├── synthetic_data/
│
├── README.md
├── requirements.txt
└── .env
```

---

# Interactive User Workflow

```text
Upload Resume
      ↓
Resume Parsing
      ↓
Text Cleaning
      ↓
Skill Extraction
      ↓
Resume Quality Analysis
      ↓
ATS Compatibility Evaluation
      ↓
Semantic Job Matching
      ↓
ATS Score Calculation
      ↓
Skill Gap Detection
      ↓
Top Job Recommendations
      ↓
AI Resume Coach
      ↓
Career Roadmap Generation
```

---

# Challenges Solved

### Resume Parsing Challenges

* Handled different resume formats
* Managed noisy PDF extraction
* Addressed Canva-style resume limitations

### NLP Challenges

* Preserved semantic meaning during cleaning
* Normalized skill representations
* Improved extraction consistency

### Explainability Challenges

* Provided reasoning behind ATS scores
* Highlighted missing skills and skill gaps
* Generated actionable recommendations

### LLM Integration Challenges

* Gemini API integration
* Prompt engineering for recruiter-style feedback
* Personalized career guidance generation

---

# Setup & Running

Full Windows PowerShell guide: **[docs/LOCAL_SETUP.md](docs/LOCAL_SETUP.md)**. Short version:

```powershell
# Backend (repository root, Python 3.11–3.13, PostgreSQL running)
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env          # set DATABASE_URL (and optionally GEMINI_API_KEY)
alembic upgrade head                 # create/upgrade the database tables
uvicorn backend.main:app --reload    # http://localhost:8000/docs

# Frontend (second window)
cd frontend
npm ci
npm run dev                          # http://localhost:5173
```

---

# Architecture (current)

```
React + TypeScript (frontend/)  ── cookie session ──►  FastAPI (backend/)
                                                        ├─ routers/ auth, resumes, analyses, consents, jobs (+ stateless routes in main.py)
                                                        ├─ services/ analysis (single scoring path), resume, skill, retrieval, ATS,
                                                        │            gemini_client + feedback/roadmap (consent-gated, validated JSON)
                                                        ├─ db/ SQLAlchemy models → PostgreSQL (migrations/ with Alembic)
                                                        ├─ storage.py private resume files (storage/)
                                                        ├─ pdf_parser/ validation + PyMuPDF/pdfplumber/pypdf + EasyOCR fallback
                                                        ├─ preprocessing/ evidence-based skill extraction (controlled vocabulary), jd_parser
                                                        ├─ matching/ embeddings, ATS formula, skill gaps
                                                        └─ retrieval/ FAISS index (TF-IDF fallback, crash-safe probe)
app/streamlit_app.py = legacy demo (not maintained for new features)
```

Documentation: [Owner handoff](OWNER_HANDOFF.md) · [Final report](docs/FINAL_REPORT.md) · [Local setup](docs/LOCAL_SETUP.md) · [API](docs/API.md) · [Database](docs/DATABASE.md) · [Security & privacy](docs/SECURITY_PRIVACY.md) · [Threat model](docs/THREAT_MODEL.md) · [Deployment](docs/DEPLOYMENT.md) · [Operations & backups](docs/OPERATIONS.md) · [Testing](docs/TESTING.md) · [Skill extraction evaluation](docs/SKILL_EXTRACTION_EVALUATION.md) · [Baseline audit](docs/BASELINE_AUDIT.md) · [Engineering log](docs/ENGINEERING_LOG.md) · [Changelog](CHANGELOG.md)

---

# API Endpoints

See [docs/API.md](docs/API.md). Main groups: `/auth/*`, `/resumes`, `/analyses`, `/consents`, `/ai/*`, recruiter `/jobs/*` and `/screenings`, stateless `/upload_resume`, `/analyze_resume`, `/rank_candidates`, operations `/health`, `/ready`.

---

# Running Tests

```powershell
python -m pytest tests -q                          # backend (SQLite by default; TEST_DATABASE_URL for PostgreSQL)
python tests\evaluate_skill_extraction.py          # skill extraction precision / recall per split
cd frontend; npm run lint; npm test; npm run build # frontend lint + unit tests (Vitest) + type-check + build
node e2e/journey.cjs                               # browser journeys (needs running backend + npm run dev; see file)
node e2e/a11y.cjs                                  # accessibility audit (axe-core, keyboard; same prerequisites)
```

---

# Scoring Methodology (as implemented, `ats-1.0`)

```text
ATS = 0.4 × semantic similarity + 0.3 × skill overlap + 0.3 × resume quality
```

* Semantic similarity: cosine similarity (all-MiniLM-L6-v2) between the cleaned resume and the supplied job description or the best-matching **sample** job (FAISS). If FAISS/embeddings are unavailable, TF-IDF is used and the response says so (`retrieval_method`, `semantic_method`).
* Skill overlap: matched job skills / all job skills × 100.
* Resume quality: ATS component of the extraction quality report.
* Missing or non-finite components count as 0; every component and the result are clamped to 0–100.
* Ranking ties: ATS, then skill overlap, then semantic score, then candidate id (recruiter jobs: file name, then id).
* Recruiter jobs: skill overlap uses the recruiter-confirmed **required** skills (or the skills detected in the description if none are set). Preferred skills are shown but never change the score. Editing a job's title, description or skills marks earlier scores as stale until the job is re-scored.

The score is a decision-support signal, not a probability of being hired. Skills are extracted from the **original** text; retrieval uses the cleaned text.

---

# Known Limitations

* Skill vocabulary is technology-focused; non-technical resumes get few skills. Skill labels used for evaluation are small and not yet human-reviewed.
* The job dataset contains 15 technology roles only; recommendations for other fields are not meaningful.
* Partial/related skills come from a small, hand-maintained list (`matching/skill_gap.py`) and do not change the score.
* Two-column PDFs may be read in mixed order (a warning is shown).
* Password reset and email verification are not available.
* Batch screening runs inside the upload request (up to 20 files); very large batches would need background processing (not built — not yet measured as necessary).
* Job-description parsing is rules-based; its suggestions must be reviewed by the recruiter. Candidate experience (years) is not extracted from resumes and is not scored.
* The real Gemini integration has not been verified with a live key in this environment (all AI tests are mocked; see `tests/manual/test_gemini_live.py`). The `google-generativeai` SDK is end-of-life; migrating to `google-genai` is still open.
* Accessibility is checked automatically (axe-core WCAG 2.1 AA, keyboard); no screen-reader session with a person has been done.
* Rate limits are kept in memory per process: run one API worker (docs/DEPLOYMENT.md).
* A real person's resume (`temp_resume.pdf`) is still in old Git history; removing it needs a history rewrite (owner decision).
* No production deployment has been performed; docs/DEPLOYMENT.md describes the required configuration.
* FAISS on Windows has not been verified (see docs/BASELINE_AUDIT.md §7); the API falls back to TF-IDF if FAISS cannot load.

---

# Current Version

### TalentSync AI v0.6 — release candidate (spec phases 0–8)

Current Capabilities:

* Semantic Resume Matching
* ATS Evaluation
* Explainable AI Insights
* Resume Quality Analysis
* AI Resume Coaching
* Career Roadmap Generation
* React application with candidate and recruiter accounts (Streamlit dashboard kept as a legacy demo)
* Saved resumes, resume versions and analysis history (PostgreSQL)
* Consent-gated Gemini features with validated, structured output
* Candidate workspace: profile, resume versions, analysis comparison, job matches, skill gaps, data export
* Recruiter workspace: jobs, rules-based requirement suggestions, batch screening with per-file status and retry, explainable ranking, comparison, analytics, CSV export
* Hardening: security headers, request limits, production-settings check, per-account sign-in limit, backup/restore and retention commands, WCAG 2.1 AA audit

---

# Planned Enhancements

### AI Engineering Roadmap

* ~~FAISS Vector Search~~ (done)
* ~~Multi-Resume Candidate Ranking~~ (done: `/rank_candidates`, Candidate Ranking page)
* Vector Database Integration
* ~~Recruiter Dashboard~~ (done: jobs, batch screening, ranking, analytics)
* Resume Bullet Rewriter
* Interview Preparation Assistant
* Multi-Language Resume Analysis
* Docker Deployment
* Cloud Deployment
* ~~User Authentication & Profiles~~ (done: accounts, roles, sessions)

---

# Future Vision

TalentSync AI aims to evolve from a resume screening application into a complete AI-powered Career Intelligence Platform that assists candidates throughout their professional growth journey—from resume optimization and job matching to personalized learning and career planning.
