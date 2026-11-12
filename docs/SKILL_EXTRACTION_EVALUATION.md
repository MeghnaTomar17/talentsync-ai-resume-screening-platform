# Skill Extraction Evaluation

## v2 — Phase 1 (2026-11-12): labelled set with splits, ambiguity rules, evidence

### Method

- **Labels:** `tests/data/skill_labels.json` (schema `talentsync.skill_labels/v2`), 37 resumes:
  - 20 synthetic resumes (written for this purpose; traps: company names, units, ordinary words, two-column text, a resume with no skills, project-only skills),
  - 1 dataset PDF (`sample_resume/sample.pdf`),
  - 16 resumes from `datasets/resumes.csv` (seeded random pick, 24 categories → 15 categories, 2,000–4,500 characters; shorter than the corpus median of 5,900 characters), labelled by reading the full text.
- **Label policy:** `expected` = skills the resume explicitly claims that map to a canonical skill in `preprocessing/skill_normalizer.py`; `acceptable` = defensible either way (counted neither as hit nor as false positive); `out_of_vocabulary` = real skills the taxonomy cannot represent yet (coverage report only).
- **Review status:** **0 of 37 cases are human-reviewed.** Labels were drafted during Phase 1. Until a reviewer sets `"reviewed": true`, the numbers below are indicative, not ground truth. The 2,484-PDF corpus is **not** labelled; category folders are not skill labels.
- **Splits (by resume):** `dev` 11 (rules designed against these; includes the frozen v1 set), `validation` 9 (checked after each rule change), `test` 17 (held out).
- **Metrics:** micro and macro precision/recall/F1 per split, per category, symbol skills and ambiguous skills (`python tests/evaluate_skill_extraction.py --markdown`).
- `temp_resume.pdf` (a real person's resume) is **no longer used** and is no longer tracked in Git; it was replaced by the synthetic case `syn_dotnet_angular`.

### Baseline (extractor v1, before any Phase 1 rule change)

| Split | Resumes | TP | FP | FN | Micro P % | Micro R % | Micro F1 % | Macro F1 % |
|---|---|---|---|---|---|---|---|---|
| dev | 11 | 103 | 8 | 1 | 92.8 | 99.0 | 95.8 | 92.0 |
| validation | 9 | 38 | 2 | 1 | 95.0 | 97.4 | 96.2 | 96.8 |
| test | 17 | 74 | 3 | 3 | 96.1 | 96.1 | 96.1 | 86.9 |

Ambiguous skills (dev): precision 61.1 %. Errors: Oracle (company), Apache HTTP Server (from "Apache Spark"), Spring → Spring Boot, React (from "React Native"), Transformers (equipment), Shell (company), Flask (lab), `ml` (unit), "Excel at" (verb), Go in prose missed, Windows ("closing windows"), AWS from a pattern-based capitalised-word rule.

Honesty note: the baseline run printed all splits, so the test errors were seen once. Two test "misses" (Python in `syn_ml_engineer`, JavaScript in `syn_frontend`) were **labelling errors** (the texts never mention them) and the labels were corrected; this is recorded in each case's `notes`. No rule was designed from a test-split error.

### After Phase 1 (extractor 2.0.0, vocabulary 2026.11.1)

| Split | Resumes | TP | FP | FN | Micro P % | Micro R % | Micro F1 % | Macro P % | Macro R % | Macro F1 % |
|---|---|---|---|---|---|---|---|---|---|---|
| dev | 11 | 104 | 0 | 0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| validation | 9 | 39 | 0 | 0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| **test (held out)** | 17 | 75 | 1 | 0 | **98.7** | **100.0** | **99.3** | 94.1 | 100.0 | 94.1 |

- Symbol skills (C++, C#, .NET, ASP.NET, Node.js, CI/CD …): 100 % precision and recall on every split (13 mentions in total — small).
- Ambiguous skills: test 10/10 correct, 0 false positives.
- Remaining held-out error: `corpus_14528265` — "AWS Entry Level Welder Certificate" (American Welding Society) → AWS. Not fixed: it was found on the test split, so it is recorded as a known limitation and must be added to a dev case before a rule is written for it.

**How to read these numbers.** dev/validation at 100 % mainly shows the rules do what they were designed to do on cases written alongside them. The test split is the better signal, and it is small (17 resumes, 76 counted skills) and unreviewed. Do not quote these numbers as general accuracy.

### What changed in the extractor

| Change | Why |
|---|---|
| Removed the pattern-based candidates (bullets, capitalised words, "word + version") | They bypassed the ambiguity rules (e.g. "Spark" → Apache Spark, a stray "AWS") and only produced vocabulary skills the alias matcher already finds |
| New `CONTEXT_ALIASES` (Go, Oracle, Windows, Excel, Flask, Spark, Rails): exact case + technical context (list item, version or allowed follower, tool preposition "in/using/with", or another technical skill within 50 characters on the same line); rejected when followed by an unknown capitalised word | Company/place names and verbs (Oracle Towers, Go Digital, "Excel at") |
| More list-only aliases (Apache, Shell, Transformers, Nest, Presentation, Chai); `ML` case-sensitive | "Apache Spark" → Apache, Shell (company), transformers (equipment), `5 ml` |
| Longest-match overlap resolution | "React Native" no longer adds React; "Microsoft SQL Server" no longer adds SQL by itself |
| `Spring` → new canonical **Spring Framework** (Spring Boot only when written) | Spring was inflated to Spring Boot |
| New aliases: apache spark/http server/web server, shell script(s)/scripting, oracle database/db, windows server, presentation skills, public speaking, spring framework/mvc, cordova, data pipelines, network/application security, ssl/tls | Coverage of the above and categorised skills that could never be extracted |
| `skill_details`: category, method, section (heading at line start), evidence snippet, evidence type (`skills_list`/`prose`), mention count, matched spellings | Explainability; evidence type is *where* a skill appears, not proficiency |
| `extractor_version`, `vocabulary_version` returned with every analysis | Reproducibility of stored results |
| Gemini extraction OFF by default everywhere; LLM suggestions kept only if they map to the vocabulary; the API rejects `enable_llm=true` (consent not implemented for it) | Privacy: resume text must not reach Gemini without consent; no uncontrolled vocabulary |

### Known limitations

- Labels are unreviewed and the set is small; synthetic cases were written by the same person who wrote the rules (bias toward the rules).
- Section detection only finds headings at the start of a line; the dataset's flattened text gets `section: null`.
- Context rules trade recall for precision: "Excel" or "Go" in prose with no tool preposition and no nearby technical skill is not extracted.
- A company name that happens to sit in a comma-separated skills list (e.g. "…, Shell, …") is still accepted.
- `confidence_score` is the mean of fixed rule weights (0.75–0.9), not a calibrated probability.
- Unlabelled corpus triage (counts, not error rates), all 2,484 resumes: Windows 373 → 288, Presentation Skills 353 → 137, Oracle Database 171 → 140, Microsoft Excel 908 → 821, Shell Scripting 31 → 24, Hugging Face Transformers 8 → 1, Apache Spark 11 → 1; zero-skill resumes 130 → 164; mean 3.8 skills per resume.

---

## v1 — 2026-09-30 (historical)

Handoff priority: *"Skill extraction from uploaded resumes has been a major known problem … audit it carefully."*

- **Evaluation set:** `tests/skill_extraction_cases.py` — 4 synthetic resumes (with deliberate traps: name initials, company names, English words that are technology names) + `sample_resume/sample.pdf` + `temp_resume.pdf` (local only, git-ignored).
- **Script:** `python tests/evaluate_skill_extraction.py --markdown`
- **Scoring:** exact canonical names, because matched/missing skills downstream are computed by exact string comparison. Skills in a case's `acceptable` set count neither way.
- **Inputs:** `raw` = text from the PDF pipeline; `cleaned` = `advanced_clean_text(raw)`. **Before the fix the React app and the backend used `cleaned`.**

## End-to-end stage trace (where information was lost)

| Stage | Observation on `temp_resume.pdf` (.NET developer) |
|---|---|
| Raw PDF → extracted text | Text extracted correctly (PyMuPDF). Two-column layout interleaves headings, but all skill words survive. |
| Extracted → cleaned text | `C#(ASP.Net)` → `c asp net`, `.NET` → `net`, casing removed. **C#, .NET, ASP.NET lost here.** |
| Cleaned → candidate skills | Alias matching finds `c`, `r` (name initial), `javascript`; capitalised-word patterns find nothing (text is lowercase). |
| Candidates → normalized | Normalizer returned lowercase keys (`angularjs`, `javascript`) and mapped canonical `REST API` → `R` via substring match. |
| Final skills shown | `R, angularjs, c, communication, innovation, javascript, problem solving, r, sql, time management` |

On raw text the same pipeline also produced names and places as skills (address/college name fragments, plus `Developed`, `SKILLS`, `Utilized` — exact tokens omitted because this resume contains personal data).

## Baseline (before)

| Case | Input | Recall % | Precision % | Extracted | Missed | False positives |
|---|---|---|---|---|---|---|
| synthetic_python_backend | raw | 11.1 | 5.7 | 35 | AWS, C++, CI/CD, Django, Docker, FastAPI, Flask, Git, GitHub Actions, MongoDB, NumPy, PostgreSQL, REST API, Redis, SQL, scikit-learn | APIs, Built, C, Databases, Implemented, Languages, Laravel, Mehta, Pune, R, SKILLS, Tools, TypeScript, aws, c, c++, django, docker, fastapi, flask, git, github, github actions, mongodb, numpy, postgres, postgresql, python, redis, rest, restful, sql, with |
| synthetic_python_backend | cleaned | 0.0 | 0.0 | 17 | AWS, C++, CI/CD, Django, Docker, FastAPI, Flask, Git, GitHub Actions, Linux, MongoDB, NumPy, PostgreSQL, Python, REST API, Redis, SQL, scikit-learn | R, TypeScript, aws, c, django, docker, fastapi, flask, git, github, github actions, mongodb, numpy, postgresql, python, redis, sql |
| synthetic_dotnet_fullstack | raw | 35.7 | 17.2 | 29 | .NET, CSS, HTML, Microsoft SQL Server, Node.js, React, Scrum, TypeScript, Web API | AWS, Built, C, Developed, DigitalOcean, FastAPI, Full, Machine Learning, R, SKILLS, Solutions, agile, asp.net, c, go, javascript, node.js, r, react, react.js, reactjs, scrum, sql, typescript |
| synthetic_dotnet_fullstack | cleaned | 14.3 | 16.7 | 12 | .NET, ASP.NET, C#, CSS, HTML, Jest, Microsoft SQL Server, Node.js, React, Scrum, TypeScript, Web API | C, c, go, javascript, node.js, r, react, scrum, sql, typescript |
| synthetic_data_scientist | raw | 20.0 | 10.3 | 29 | Apache Spark, Communication, Machine Learning, Matplotlib, Microsoft Excel, Natural Language Processing, NumPy, Pandas, Power BI, PyTorch, TensorFlow, XGBoost | Aman, Analyst, Built, C, Datadog, Delhi, Foods, R, Skills, Valley, communication, deep learning, leadership, machine learning, matplotlib, natural language processing, nlp, numpy, pandas, pytorch, sklearn, spark, spring, spring boot, tensorflow, xgboost |
| synthetic_data_scientist | cleaned | 6.7 | 6.7 | 15 | Apache Spark, Communication, Deep Learning, Machine Learning, Matplotlib, Microsoft Excel, Natural Language Processing, NumPy, Pandas, Power BI, PyTorch, Tableau, TensorFlow, XGBoost | C, Python, communication, deep learning, leadership, machine learning, matplotlib, natural language processing, numpy, pandas, pytorch, spring boot, tensorflow, xgboost |
| synthetic_non_technical_traps | raw | 25.0 | 7.1 | 14 | Communication, Microsoft Excel, Negotiation | C, Managed, Neha, R, Sales, Skills, TypeScript, communication, go, negotiation, oracle, swift, time management |
| synthetic_non_technical_traps | cleaned | 0.0 | 0.0 | 7 | Communication, Microsoft Excel, Negotiation, Time Management | C, R, communication, go, negotiation, swift, time management |
| sample_resume/sample.pdf | raw | 11.1 | 1.9 | 54 | Active Directory, Communication, Microsoft Exchange, Microsoft Office, PowerShell, SQL, Scrum, VMware | Adobe XD, Build, Built, Business, C, Cassandra, DEXIS, DePaul, Defined, Dental, Deploy, Deployed, Designed, Ghost, Go, Houston, Installed, JavaScript, KPIs, Maintained, Managed, Milestone, Name, Novell, Obtained, PBX, Paine, Pandas, R, SaaS, Skills, Slack, Snap, Staff, State, Sydney, Tested, Time Management, TypeScript, Video, Vista, Weights & Biases, Wetzel, Windows 7, Windows XP, budget, communication, database, laptops, phones, powershell, scrum, sql |
| sample_resume/sample.pdf | cleaned | 0.0 | 0.0 | 5 | Active Directory, Communication, Microsoft Exchange, Microsoft Office, PowerShell, SQL, Scrum, VMware, Windows | TypeScript, communication, powershell, scrum, sql |
| temp_resume.pdf (local only) | raw | 28.6 | 11.1 | 36 | .NET, AngularJS, CSS, Communication, HTML, Problem Solving, REST API, SQL, Time Management, Web API | APIs, AWS, Adaptability, [5 address/name tokens], C, Detail, Developed, FastAPI, Full, Implemented, LANGUAGES, Machine Learning, R, SKILLS, Sale, TypeScript, Utilized, angularjs, asp.net, c, communication, developing, innovation, javascript, management skills, r, restful, sql |
| temp_resume.pdf (local only) | cleaned | 7.1 | 9.1 | 11 | .NET, ASP.NET, AngularJS, C#, CSS, Communication, HTML, Problem Solving, QlikView, REST API, SQL, Time Management, Web API | R, angularjs, c, communication, innovation, javascript, problem solving, r, sql, time management |

| Input | Micro recall % | Micro precision % | TP | FP | Missed |
|---|---|---|---|---|---|
| raw | 21.6 | 8.1 | 16 | 181 | 58 |
| cleaned | 5.4 | 6.0 | 4 | 63 | 70 |

## After the fix

| Case | Input | Recall % | Precision % | Extracted | Missed | False positives |
|---|---|---|---|---|---|---|
| synthetic_python_backend | raw | 100.0 | 100.0 | 19 | - | - |
| synthetic_python_backend | cleaned | 88.9 | 100.0 | 17 | C++, CI/CD | - |
| synthetic_dotnet_fullstack | raw | 100.0 | 100.0 | 15 | - | - |
| synthetic_dotnet_fullstack | cleaned | 71.4 | 100.0 | 11 | .NET, ASP.NET, C#, Node.js | - |
| synthetic_data_scientist | raw | 100.0 | 100.0 | 16 | - | - |
| synthetic_data_scientist | cleaned | 93.3 | 100.0 | 15 | Microsoft Excel | - |
| synthetic_non_technical_traps | raw | 100.0 | 80.0 | 5 | - | Oracle Database |
| synthetic_non_technical_traps | cleaned | 100.0 | 80.0 | 5 | - | Oracle Database |
| sample_resume/sample.pdf | raw | 100.0 | 100.0 | 9 | - | - |
| sample_resume/sample.pdf | cleaned | 100.0 | 100.0 | 9 | - | - |
| temp_resume.pdf (local only) | raw | 100.0 | 100.0 | 15 | - | - |
| temp_resume.pdf (local only) | cleaned | 78.6 | 100.0 | 12 | .NET, ASP.NET, C# | - |

| Input | Micro recall % | Micro precision % | TP | FP | Missed |
|---|---|---|---|---|---|
| raw | 100.0 | 98.7 | 74 | 1 | 0 |
| cleaned | 86.5 | 98.5 | 64 | 1 | 10 |

## Summary

| Input used by the app | Recall | Precision |
|---|---|---|
| Before (cleaned text, old extractor) | 5.4 % | 6.0 % |
| After (raw text, fixed extractor) | 100 % | 98.7 % |

- The remaining false positive is `Oracle Database` from the company name *Oracle Towers Realty* — a genuine ambiguity that a vocabulary matcher cannot resolve (known limitation B19).
- The cleaned-text rows show why skills must be extracted from raw text: even with the fixed extractor, cleaning still destroys C++, C#, .NET, Node.js and CI/CD.
- The set is small and was used while fixing, so it is a regression gate, not an unbiased benchmark. A spot check on unlabelled dataset resumes (IT, Engineering, HR, Chef) and four `jobs.csv` descriptions showed no obvious false positives; non-technical domains get few skills because the vocabulary is technology-focused.
