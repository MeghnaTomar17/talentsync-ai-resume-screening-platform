# Phase 2B.5 — Frozen Relevance Benchmark: Final Results

## Executive summary

This report scores the frozen, owner-approved relevance judgments against existing rankings. It evaluates a small synthetic engineering benchmark, not real-world recommendation quality, hiring accuracy, candidate quality, or causally measured model improvement.

Across 15 hand-authored synthetic recommendation profiles, production Sentence Transformer + FAISS (B) has aggregate P@5 **62.67%** and NDCG@5 **0.6208**, compared with production TF-IDF (A) at **46.67%** and **0.5357**. B versus A is +16.00 percentage points P@5 and +8.51 pp NDCG@5. Shared-clean-input TF-IDF (C) is close to B on NDCG@5 (**0.6264**) and exceeds B by 0.56 pp, while B leads C by 4.00 pp on P@5. The profile-level results contain both wins and regressions.

Across five synthetic recruiter jobs, semantic-only, TF-IDF-only, and combined ATS all have P@1=100%, P@3=53.33%, P@5=40.00%. NDCG@5 is 0.9744, 0.9707, and 0.9719 respectively; full-list MAP is 0.9867, 0.9619, and 0.9583. The sample is too small to support hiring or deployment conclusions.

## Frozen benchmark and annotation provenance

- Recommendation judgments: **198** unique query-description pairs over **15** synthetic profiles. Grade 0/1/2/3 counts: **23/74/66/35**; relevant at grade ≥2: **101**.
- Recruiter judgments: **50**, a complete **5-job × 10-candidate** matrix. Grade 0/1/2/3 counts: **15/24/6/5**; relevant at grade ≥2: **11**.
- All 248 labels are AI-assisted and explicitly approved by the owner. No independent second annotator or adjudication study was performed. Row rationales were reviewed in the annotation conversation; CSV notes provide standardized provenance.
- Recommendation CSV SHA-256: `dd3ad4497c201d69be2b2f0b7f7b2c5eda21d7da111460aae60374d0feda8a4b` (matches sidecar). Recruiter CSV SHA-256: `e4e91e4fafbb77f5145e7ee2888f75e006dc1764f1c7894f7c4907e52f34ea9a` (matches sidecar). Original blinded worksheets and ranking provenance are preserved; non-annotation fields and identifiers were verified unchanged.
- Corpus: **2,277** job rows, SHA-256 `cf186f2f1dc7c920b201af17dae43de1d5ce15f3d6bcae94934a71775f5f1630`. Query profiles SHA-256 `4463c4c9bf1c49d888d92af80c7ef007bc5d379bdf9de087f44d309d1951b152`. FAISS index SHA-256 `b80e508e08ae84fd0c7af5be47100629b189baac250f2bfbce1634776c62068f`; metadata SHA-256 `6a5927b52d7873e6f8bea00cbe8efbcece2185c2353abbb153c08e965fb7d8ae`.

The held-out judgments and results are now visible. Do not treat these judgments as a fresh blind evaluation after future tuning.

## Systems and metric policy

Recommendation comparison: A = production TF-IDF fallback; B = production Sentence Transformer + FAISS; C = evaluation-only TF-IDF using shared semantic preprocessing; D = exact cosine over frozen FAISS vectors, used only as an index correctness oracle and not as an independent relevance model.

Recruiter comparison: direct semantic similarity; pairwise TF-IDF; existing combined ATS. Existing weights stayed at 40% semantic, 30% skill overlap, 30% heuristic quality. The ATS score is a ranking score, not a probability.

Binary relevance threshold is grade ≥2. Precision uses fixed K denominators. Judged Recall divides relevant retrieved judgments by relevant judged items, not by all corpus items. NDCG gain is `2^grade - 1`. Unjudged recommendation items count as grade 0 under the frozen conservative policy; judged coverage is reported. Exact duplicate job descriptions are grouped per query to prevent duplicate credit. All 15 profiles contain at least one grade ≥2 judgment; no query is excluded for lack of a relevant judged item. Recruiter rankings are fully judged across all 10 candidates, so full-ranking MAP is defined.

## Environment and commands

Recorded isolated evaluation environment: CPython **3.12.10**, Windows 11 x64 (`Windows-11-10.0.26300-SP0`). The app `.venv` and dependencies were not modified. The environment gate checked **210** exact dependency pins with **0** mismatches; `pip check` exit **0** (“No broken requirements found”). Key versions: FAISS CPU 1.15.1, NumPy 2.4.6, PyTorch 2.13.0 (CPU build), Sentence Transformers 5.6.0, Transformers 5.10.4, NLTK 3.10.4, scikit-learn 1.8.0.

NLTK stopwords were available (198 English words), WordNet available (8 dog synsets), cleaner mode `nltk`. Cached `all-MiniLM-L6-v2` revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` matched the frozen manifest. Offline model loading was used, downloads disabled. Corpus/index checksums matched; FAISS contains 2,277 vectors of dimension 384. The environment report records: application venv unchanged; application dependencies unchanged; database not accessed; live provider not called; no model download.

Recorded commands and results:

```powershell
$evalVenv = Join-Path $env:LOCALAPPDATA 'Temp\talentsync-phase2b-venv'
$env:NLTK_DATA = Join-Path $env:APPDATA 'nltk_data'
$env:HF_HOME = Join-Path $env:USERPROFILE '.cache\huggingface'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
& (Join-Path $evalVenv 'Scripts\python.exe') tests\evaluate_retrieval_benchmark.py --check-environment
# Exit 0 in Phase 2B.4: environment and cached asset gates passed.
& (Join-Path $evalVenv 'Scripts\python.exe') tests\evaluate_retrieval_benchmark.py --score-reviewed --confirm-frozen
# Exit 0 in Phase 2B.4: saved the original preregistered retrieval_metrics.json.
& (Join-Path $evalVenv 'Scripts\python.exe') -m pytest tests\test_retrieval_benchmark_metrics.py -q
# Final Phase 2B.5 rerun exit 0: 19 passed in 6.49s (three new Phase 2B tests).
& (Join-Path $evalVenv 'Scripts\python.exe') tests\verify_retrieval_frozen_metrics.py
# Phase 2B.5 exit 0: 248 judgments and score tables recomputed in a temporary directory.
& (Join-Path $evalVenv 'Scripts\python.exe') tests\evaluate_retrieval_bootstrap_sensitivity.py
# Phase 2B.5 exit 0: separate exploratory JSON generated.
& (Join-Path $evalVenv 'Scripts\python.exe') -m pytest tests\test_pipeline_reliability.py -q -k 'crashing_faiss_probe or index_metadata_mismatch_is_detected or missing_index_is_reported or shipped_index_is_valid or shipped_index_was_built_with_the_current_text_cleaning'
# Phase 2B.5 exit 0: 5 passed, 29 deselected in 49.40s; five SWIG deprecation warnings.
& (Join-Path $evalVenv 'Scripts\python.exe') -m pytest -q tests\test_skill_extraction.py tests\test_evaluate_skill_extraction_benchmark.py
# Prior Phase 2B.4 run: 67 passed in 28.21s, five SWIG deprecation warnings; not rerun in Phase 2B.5 because NLP/application code did not change.
```

No AI provider, paid API, database, or model download was used. Ranking pools were not regenerated. The benchmark command uses already frozen rankings/provenance and the final CSV hashes.

## Recommendation aggregate comparison

Macro means across 15 profiles. All metrics include 15 profiles (0 excluded); coverage and binary metrics use the frozen definitions above.

| System | P@1 | P@3 | P@5 | judged_coverage@5 | judged_Recall@5 | MRR@5 | NDCG@5 | HitRate@5 | Excluded queries |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A · Production TF-IDF | 46.67% | 51.11% | 46.67% | 100.00% | 31.60% | 59.33% | 53.57% | 86.67% | 0 |
| B · Production Sentence Transformer + FAISS | 66.67% | 62.22% | 62.67% | 100.00% | 46.65% | 78.33% | 62.08% | 93.33% | 0 |
| C · Shared-clean-input TF-IDF | 60.00% | 53.33% | 58.67% | 100.00% | 42.21% | 71.67% | 62.64% | 86.67% | 0 |

### Per-query recommendation results

All metrics are shown for each query/system pair, along with synthetic target role and experience level.

| Query | Role | Experience | System | P@1 | P@3 | P@5 | judged_coverage@5 | judged_Recall@5 | MRR@5 | NDCG@5 | HitRate@5 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Q01 | Backend development | entry | A · Production TF-IDF | 0.00% | 0.00% | 20.00% | 100.00% | 20.00% | 25.00% | 15.77% | 100.00% |
| Q01 | Backend development | entry | B · Production Sentence Transformer + FAISS | 0.00% | 33.33% | 60.00% | 100.00% | 60.00% | 50.00% | 48.10% | 100.00% |
| Q01 | Backend development | entry | C · Shared-clean-input TF-IDF | 0.00% | 0.00% | 40.00% | 100.00% | 40.00% | 25.00% | 39.89% | 100.00% |
| Q02 | Frontend and JavaScript development | entry | A · Production TF-IDF | 0.00% | 0.00% | 20.00% | 100.00% | 20.00% | 20.00% | 17.31% | 100.00% |
| Q02 | Frontend and JavaScript development | entry | B · Production Sentence Transformer + FAISS | 100.00% | 66.67% | 60.00% | 100.00% | 60.00% | 100.00% | 69.76% | 100.00% |
| Q02 | Frontend and JavaScript development | entry | C · Shared-clean-input TF-IDF | 0.00% | 66.67% | 40.00% | 100.00% | 40.00% | 50.00% | 50.32% | 100.00% |
| Q03 | Full-stack development | experienced | A · Production TF-IDF | 0.00% | 0.00% | 20.00% | 100.00% | 10.00% | 25.00% | 23.11% | 100.00% |
| Q03 | Full-stack development | experienced | B · Production Sentence Transformer + FAISS | 100.00% | 100.00% | 100.00% | 100.00% | 50.00% | 100.00% | 62.44% | 100.00% |
| Q03 | Full-stack development | experienced | C · Shared-clean-input TF-IDF | 100.00% | 33.33% | 60.00% | 100.00% | 30.00% | 100.00% | 41.31% | 100.00% |
| Q04 | Java development | experienced | A · Production TF-IDF | 100.00% | 100.00% | 60.00% | 100.00% | 50.00% | 100.00% | 81.52% | 100.00% |
| Q04 | Java development | experienced | B · Production Sentence Transformer + FAISS | 0.00% | 0.00% | 40.00% | 100.00% | 33.33% | 25.00% | 46.17% | 100.00% |
| Q04 | Java development | experienced | C · Shared-clean-input TF-IDF | 100.00% | 66.67% | 80.00% | 100.00% | 66.67% | 100.00% | 85.73% | 100.00% |
| Q05 | Django development | mid | A · Production TF-IDF | 100.00% | 100.00% | 80.00% | 100.00% | 40.00% | 100.00% | 68.18% | 100.00% |
| Q05 | Django development | mid | B · Production Sentence Transformer + FAISS | 100.00% | 100.00% | 100.00% | 100.00% | 50.00% | 100.00% | 68.39% | 100.00% |
| Q05 | Django development | mid | C · Shared-clean-input TF-IDF | 100.00% | 100.00% | 100.00% | 100.00% | 50.00% | 100.00% | 74.47% | 100.00% |
| Q06 | Node.js development | mid | A · Production TF-IDF | 100.00% | 100.00% | 80.00% | 100.00% | 36.36% | 100.00% | 81.38% | 100.00% |
| Q06 | Node.js development | mid | B · Production Sentence Transformer + FAISS | 100.00% | 100.00% | 100.00% | 100.00% | 45.45% | 100.00% | 57.55% | 100.00% |
| Q06 | Node.js development | mid | C · Shared-clean-input TF-IDF | 100.00% | 100.00% | 100.00% | 100.00% | 45.45% | 100.00% | 73.97% | 100.00% |
| Q07 | DevOps and cloud | experienced | A · Production TF-IDF | 100.00% | 100.00% | 100.00% | 100.00% | 45.45% | 100.00% | 92.50% | 100.00% |
| Q07 | DevOps and cloud | experienced | B · Production Sentence Transformer + FAISS | 100.00% | 100.00% | 100.00% | 100.00% | 45.45% | 100.00% | 87.77% | 100.00% |
| Q07 | DevOps and cloud | experienced | C · Shared-clean-input TF-IDF | 100.00% | 100.00% | 100.00% | 100.00% | 45.45% | 100.00% | 91.65% | 100.00% |
| Q08 | Database administration | experienced | A · Production TF-IDF | 100.00% | 100.00% | 80.00% | 100.00% | 44.44% | 100.00% | 58.41% | 100.00% |
| Q08 | Database administration | experienced | B · Production Sentence Transformer + FAISS | 100.00% | 100.00% | 80.00% | 100.00% | 44.44% | 100.00% | 66.84% | 100.00% |
| Q08 | Database administration | experienced | C · Shared-clean-input TF-IDF | 100.00% | 66.67% | 80.00% | 100.00% | 44.44% | 100.00% | 57.74% | 100.00% |
| Q09 | Machine learning | mid | A · Production TF-IDF | 0.00% | 66.67% | 80.00% | 100.00% | 44.44% | 50.00% | 57.18% | 100.00% |
| Q09 | Machine learning | mid | B · Production Sentence Transformer + FAISS | 100.00% | 100.00% | 80.00% | 100.00% | 44.44% | 100.00% | 63.23% | 100.00% |
| Q09 | Machine learning | mid | C · Shared-clean-input TF-IDF | 0.00% | 66.67% | 80.00% | 100.00% | 44.44% | 50.00% | 57.18% | 100.00% |
| Q10 | Mobile development | entry | A · Production TF-IDF | 0.00% | 0.00% | 0.00% | 100.00% | 0.00% | 0.00% | 40.89% | 0.00% |
| Q10 | Mobile development | entry | B · Production Sentence Transformer + FAISS | 100.00% | 33.33% | 40.00% | 100.00% | 66.67% | 100.00% | 79.36% | 100.00% |
| Q10 | Mobile development | entry | C · Shared-clean-input TF-IDF | 0.00% | 0.00% | 0.00% | 100.00% | 0.00% | 0.00% | 40.89% | 0.00% |
| Q11 | Entry-level software engineering | entry | A · Production TF-IDF | 0.00% | 0.00% | 0.00% | 100.00% | 0.00% | 0.00% | 32.14% | 0.00% |
| Q11 | Entry-level software engineering | entry | B · Production Sentence Transformer + FAISS | 0.00% | 33.33% | 20.00% | 100.00% | 33.33% | 50.00% | 51.46% | 100.00% |
| Q11 | Entry-level software engineering | entry | C · Shared-clean-input TF-IDF | 0.00% | 33.33% | 40.00% | 100.00% | 66.67% | 50.00% | 70.34% | 100.00% |
| Q12 | Experienced software engineering | senior | A · Production TF-IDF | 0.00% | 66.67% | 40.00% | 100.00% | 33.33% | 50.00% | 60.53% | 100.00% |
| Q12 | Experienced software engineering | senior | B · Production Sentence Transformer + FAISS | 100.00% | 100.00% | 80.00% | 100.00% | 66.67% | 100.00% | 90.99% | 100.00% |
| Q12 | Experienced software engineering | senior | C · Shared-clean-input TF-IDF | 100.00% | 33.33% | 60.00% | 100.00% | 50.00% | 100.00% | 80.07% | 100.00% |
| Q13 | Network operations moving toward cloud | mid | A · Production TF-IDF | 100.00% | 100.00% | 80.00% | 100.00% | 80.00% | 100.00% | 82.48% | 100.00% |
| Q13 | Network operations moving toward cloud | mid | B · Production Sentence Transformer + FAISS | 0.00% | 0.00% | 0.00% | 100.00% | 0.00% | 0.00% | 22.95% | 0.00% |
| Q13 | Network operations moving toward cloud | mid | C · Shared-clean-input TF-IDF | 100.00% | 66.67% | 60.00% | 100.00% | 60.00% | 100.00% | 74.70% | 100.00% |
| Q14 | Data engineering | mid | A · Production TF-IDF | 0.00% | 0.00% | 20.00% | 100.00% | 25.00% | 20.00% | 30.83% | 100.00% |
| Q14 | Data engineering | mid | B · Production Sentence Transformer + FAISS | 100.00% | 33.33% | 60.00% | 100.00% | 75.00% | 100.00% | 68.81% | 100.00% |
| Q14 | Data engineering | mid | C · Shared-clean-input TF-IDF | 0.00% | 0.00% | 0.00% | 100.00% | 0.00% | 0.00% | 24.42% | 0.00% |
| Q15 | Cybersecurity | experienced | A · Production TF-IDF | 100.00% | 33.33% | 20.00% | 100.00% | 25.00% | 100.00% | 61.31% | 100.00% |
| Q15 | Cybersecurity | experienced | B · Production Sentence Transformer + FAISS | 0.00% | 33.33% | 20.00% | 100.00% | 25.00% | 50.00% | 47.37% | 100.00% |
| Q15 | Cybersecurity | experienced | C · Shared-clean-input TF-IDF | 100.00% | 66.67% | 40.00% | 100.00% | 50.00% | 100.00% | 76.94% | 100.00% |

### Descriptive experience-level means

These are simple, unweighted profile means (sample sizes shown), not independent role-family replications.

| Experience | n | System | P@5 | Judged Recall@5 | MRR@5 | NDCG@5 |
| --- | --- | --- | --- | --- | --- | --- |
| entry | 4 | A · Production TF-IDF | 10.00% | 10.00% | 11.25% | 26.53% |
| entry | 4 | B · Production Sentence Transformer + FAISS | 45.00% | 55.00% | 75.00% | 62.17% |
| entry | 4 | C · Shared-clean-input TF-IDF | 30.00% | 36.67% | 31.25% | 50.36% |
| experienced | 5 | A · Production TF-IDF | 56.00% | 34.98% | 85.00% | 63.37% |
| experienced | 5 | B · Production Sentence Transformer + FAISS | 68.00% | 39.65% | 75.00% | 62.12% |
| experienced | 5 | C · Shared-clean-input TF-IDF | 72.00% | 47.31% | 100.00% | 70.68% |
| mid | 5 | A · Production TF-IDF | 68.00% | 45.16% | 74.00% | 64.01% |
| mid | 5 | B · Production Sentence Transformer + FAISS | 68.00% | 42.98% | 80.00% | 56.19% |
| mid | 5 | C · Shared-clean-input TF-IDF | 68.00% | 39.98% | 70.00% | 60.95% |
| senior | 1 | A · Production TF-IDF | 40.00% | 33.33% | 50.00% | 60.53% |
| senior | 1 | B · Production Sentence Transformer + FAISS | 80.00% | 66.67% | 100.00% | 90.99% |
| senior | 1 | C · Shared-clean-input TF-IDF | 60.00% | 50.00% | 100.00% | 80.07% |

### Recommendation comparative changes

| Comparison | Metric | Absolute Δ | Relative Δ vs baseline |
| --- | --- | --- | --- |
| B · Production Sentence Transformer + FAISS − A · Production TF-IDF | P@1 | +20.00 pp | +42.86% |
| B · Production Sentence Transformer + FAISS − A · Production TF-IDF | P@3 | +11.11 pp | +21.74% |
| B · Production Sentence Transformer + FAISS − A · Production TF-IDF | P@5 | +16.00 pp | +34.29% |
| B · Production Sentence Transformer + FAISS − A · Production TF-IDF | judged_coverage@5 | +0.00 pp | +0.00% |
| B · Production Sentence Transformer + FAISS − A · Production TF-IDF | judged_Recall@5 | +15.05 pp | +47.62% |
| B · Production Sentence Transformer + FAISS − A · Production TF-IDF | MRR@5 | +19.00 pp | +32.02% |
| B · Production Sentence Transformer + FAISS − A · Production TF-IDF | NDCG@5 | +8.51 pp | +15.88% |
| B · Production Sentence Transformer + FAISS − A · Production TF-IDF | HitRate@5 | +6.67 pp | +7.69% |
| B · Production Sentence Transformer + FAISS − C · Shared-clean-input TF-IDF | P@1 | +6.67 pp | +11.11% |
| B · Production Sentence Transformer + FAISS − C · Shared-clean-input TF-IDF | P@3 | +8.89 pp | +16.67% |
| B · Production Sentence Transformer + FAISS − C · Shared-clean-input TF-IDF | P@5 | +4.00 pp | +6.82% |
| B · Production Sentence Transformer + FAISS − C · Shared-clean-input TF-IDF | judged_coverage@5 | +0.00 pp | +0.00% |
| B · Production Sentence Transformer + FAISS − C · Shared-clean-input TF-IDF | judged_Recall@5 | +4.44 pp | +10.53% |
| B · Production Sentence Transformer + FAISS − C · Shared-clean-input TF-IDF | MRR@5 | +6.67 pp | +9.30% |
| B · Production Sentence Transformer + FAISS − C · Shared-clean-input TF-IDF | NDCG@5 | -0.56 pp | -0.90% |
| B · Production Sentence Transformer + FAISS − C · Shared-clean-input TF-IDF | HitRate@5 | +6.67 pp | +7.69% |

| Comparison | Metric | Wins | Ties | Losses |
| --- | --- | --- | --- | --- |
| B · Production Sentence Transformer + FAISS vs A · Production TF-IDF | P@5 | 9 | 4 | 2 |
| B · Production Sentence Transformer + FAISS vs A · Production TF-IDF | NDCG@5 | 10 | 0 | 5 |
| B · Production Sentence Transformer + FAISS vs A · Production TF-IDF | MRR@5 | 8 | 4 | 3 |
| B · Production Sentence Transformer + FAISS vs C · Shared-clean-input TF-IDF | P@5 | 6 | 5 | 4 |
| B · Production Sentence Transformer + FAISS vs C · Shared-clean-input TF-IDF | NDCG@5 | 8 | 0 | 7 |
| B · Production Sentence Transformer + FAISS vs C · Shared-clean-input TF-IDF | MRR@5 | 5 | 7 | 3 |

Paired bootstrap results (left minus right, 95% percentile intervals, 2,000 resamples, seed `20261212`):

| Pair (left − right) | Metric | Mean Δ | 95% CI | n | Resamples | Seed |
| --- | --- | --- | --- | --- | --- | --- |
| A production tfidf minus B production faiss | P@5 | -16.00 pp | [-16.00, -16.00] pp | 15 | 2000 | 20261212 |
| A production tfidf minus B production faiss | NDCG@5 | -8.51 pp | [-8.51, -8.51] pp | 15 | 2000 | 20261212 |
| A production tfidf minus C shared clean input tfidf | P@5 | -12.00 pp | [-12.00, -12.00] pp | 15 | 2000 | 20261212 |
| A production tfidf minus C shared clean input tfidf | NDCG@5 | -9.07 pp | [-9.07, -9.07] pp | 15 | 2000 | 20261212 |
| B production faiss minus C shared clean input tfidf | P@5 | +4.00 pp | [+4.00, +4.00] pp | 15 | 2000 | 20261212 |
| B production faiss minus C shared clean input tfidf | NDCG@5 | -0.56 pp | [-0.56, -0.56] pp | 15 | 2000 | 20261212 |

**Bootstrap limitation:** there are 15 distinct target-role strata for 15 profiles—one profile per stratum. Every role-stratified resample therefore includes the same one profile from each stratum. The intervals collapse to the observed paired differences and do not provide meaningful uncertainty estimates or evidence of significance. The frozen configured policy was preserved; no post-hoc alternative interval was substituted.

### Exploratory unstratified sensitivity analysis

This separate analysis resamples the same 15 paired query profiles with replacement, without role stratification (2,000 resamples, seed `20261212`, percentile 95% intervals). Query IDs are lexicographically sorted before sampling so this exploratory helper is deterministic. It uses only frozen per-query results; it does not rerun retrieval or alter the preregistered JSON. Positive values are left-system minus right-system.

| Pair (left − right) | Metric | Mean Δ | Exploratory 95% CI |
|---|---|---:|---:|
| A TF-IDF − B FAISS | P@5 | -16.00 pp | [-33.33, +2.67] pp |
| A TF-IDF − B FAISS | NDCG@5 | -8.51 pp | [-23.94, +7.79] pp |
| A TF-IDF − C shared-clean TF-IDF | P@5 | -12.00 pp | [-20.00, -2.67] pp |
| A TF-IDF − C shared-clean TF-IDF | NDCG@5 | -9.07 pp | [-16.44, -2.07] pp |
| B FAISS − C shared-clean TF-IDF | P@5 | +4.00 pp | [-10.67, +18.67] pp |
| B FAISS − C shared-clean TF-IDF | NDCG@5 | -0.56 pp | [-13.41, +13.16] pp |

These are exploratory sensitivity intervals over a small synthetic set, not preregistered results and not evidence of real-world statistical significance. The existing helper used for preregistered bootstrap intervals iterates a set intersection, so seeded recruiter interval bounds varied slightly across processes in the read-only recomputation check. The original saved intervals were preserved. The recomputation matched every per-query score, aggregate, point difference, and all other saved fields; the verifier deliberately excludes only CI endpoints from equality. The new exploratory helper sorts query IDs and has a deterministic test. See `evaluation_results/phase2b/exploratory_bootstrap_sensitivity.json` and `tests/evaluate_retrieval_bootstrap_sensitivity.py`.

## Recruiter ranking aggregate comparison

Macro means across five synthetic jobs. Each job has a fully judged ranking over ten candidates; each synthetic job also includes one particularly strong specialist candidate, limiting benchmark difficulty.

| System | P@1 | P@3 | P@5 | judged_Recall@1 | judged_Recall@3 | judged_Recall@5 | judged_Recall@10 | MRR_full | NDCG@5 | MAP_full |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Direct semantic similarity | 100.00% | 53.33% | 40.00% | 73.33% | 90.00% | 96.67% | 100.00% | 100.00% | 97.44% | 98.67% |
| Pairwise TF-IDF similarity | 100.00% | 53.33% | 40.00% | 73.33% | 90.00% | 96.67% | 100.00% | 100.00% | 97.07% | 96.19% |
| Production combined ATS | 100.00% | 53.33% | 40.00% | 73.33% | 90.00% | 96.67% | 100.00% | 100.00% | 97.19% | 95.83% |

### Per-job recruiter metrics

| Synthetic job | System | P@1 | P@3 | P@5 | judged_Recall@1 | judged_Recall@3 | judged_Recall@5 | judged_Recall@10 | MRR_full | NDCG@5 | MAP_full |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| RJ01 | Direct semantic similarity | 100.00% | 100.00% | 100.00% | 16.67% | 50.00% | 83.33% | 100.00% | 100.00% | 88.51% | 93.33% |
| RJ01 | Pairwise TF-IDF similarity | 100.00% | 100.00% | 100.00% | 16.67% | 50.00% | 83.33% | 100.00% | 100.00% | 100.00% | 97.62% |
| RJ01 | Production combined ATS | 100.00% | 100.00% | 100.00% | 16.67% | 50.00% | 83.33% | 100.00% | 100.00% | 88.51% | 95.83% |
| RJ02 | Direct semantic similarity | 100.00% | 66.67% | 40.00% | 50.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% |
| RJ02 | Pairwise TF-IDF similarity | 100.00% | 66.67% | 40.00% | 50.00% | 100.00% | 100.00% | 100.00% | 100.00% | 93.22% | 83.33% |
| RJ02 | Production combined ATS | 100.00% | 66.67% | 40.00% | 50.00% | 100.00% | 100.00% | 100.00% | 100.00% | 97.44% | 83.33% |
| RJ03 | Direct semantic similarity | 100.00% | 33.33% | 20.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% |
| RJ03 | Pairwise TF-IDF similarity | 100.00% | 33.33% | 20.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% |
| RJ03 | Production combined ATS | 100.00% | 33.33% | 20.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% |
| RJ04 | Direct semantic similarity | 100.00% | 33.33% | 20.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% |
| RJ04 | Pairwise TF-IDF similarity | 100.00% | 33.33% | 20.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% |
| RJ04 | Production combined ATS | 100.00% | 33.33% | 20.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% |
| RJ05 | Direct semantic similarity | 100.00% | 33.33% | 20.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 98.68% | 100.00% |
| RJ05 | Pairwise TF-IDF similarity | 100.00% | 33.33% | 20.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 92.12% | 100.00% |
| RJ05 | Production combined ATS | 100.00% | 33.33% | 20.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% |

### First relevant and highest-grade candidate ranks

“First grade ≥2” is the first relevant candidate position; “first grade 3” is the highest-rated judgment position. Complete orders are represented as candidate ID:grade.

| Job | System | First grade ≥2 rank | First grade 3 rank | Complete order (candidate:grade) |
| --- | --- | --- | --- | --- |
| RJ01 | Direct semantic similarity | 1 | 2 | C01:2, C05:3, C03:2, C04:2, C06:2, C07:1, C10:1, C08:1, C02:1, C09:2 |
| RJ01 | Pairwise TF-IDF similarity | 1 | 1 | C05:3, C03:2, C01:2, C06:2, C04:2, C07:1, C09:2, C02:1, C08:1, C10:1 |
| RJ01 | Production combined ATS | 1 | 2 | C01:2, C05:3, C03:2, C04:2, C06:2, C07:1, C08:1, C09:2, C10:1, C02:1 |
| RJ02 | Direct semantic similarity | 1 | 1 | C02:3, C03:2, C06:1, C01:1, C10:1, C05:1, C04:0, C07:0, C09:0, C08:0 |
| RJ02 | Pairwise TF-IDF similarity | 1 | 1 | C02:3, C06:1, C03:2, C04:0, C05:1, C10:1, C01:1, C07:0, C09:0, C08:0 |
| RJ02 | Production combined ATS | 1 | 1 | C02:3, C06:1, C03:2, C01:1, C10:1, C05:1, C04:0, C07:0, C09:0, C08:0 |
| RJ03 | Direct semantic similarity | 1 | 1 | C07:3, C03:1, C06:1, C01:1, C05:1, C04:0, C08:1, C10:0, C09:1, C02:0 |
| RJ03 | Pairwise TF-IDF similarity | 1 | 1 | C07:3, C06:1, C03:1, C08:1, C01:1, C04:0, C09:1, C05:1, C10:0, C02:0 |
| RJ03 | Production combined ATS | 1 | 1 | C07:3, C01:1, C08:1, C03:1, C06:1, C05:1, C04:0, C10:0, C09:1, C02:0 |
| RJ04 | Direct semantic similarity | 1 | 1 | C08:3, C04:1, C01:1, C05:1, C03:1, C06:1, C07:1, C10:0, C02:0, C09:1 |
| RJ04 | Pairwise TF-IDF similarity | 1 | 1 | C08:3, C01:1, C04:1, C03:1, C06:1, C07:1, C05:1, C09:1, C02:0, C10:0 |
| RJ04 | Production combined ATS | 1 | 1 | C08:3, C04:1, C01:1, C05:1, C03:1, C06:1, C09:1, C07:1, C10:0, C02:0 |
| RJ05 | Direct semantic similarity | 1 | 1 | C09:3, C01:1, C03:0, C05:1, C07:1, C02:0, C10:0, C08:0, C04:0, C06:0 |
| RJ05 | Pairwise TF-IDF similarity | 1 | 1 | C09:3, C03:0, C07:1, C06:0, C05:1, C08:0, C01:1, C04:0, C10:0, C02:0 |
| RJ05 | Production combined ATS | 1 | 1 | C09:3, C01:1, C05:1, C07:1, C08:0, C03:0, C02:0, C10:0, C04:0, C06:0 |

### Combined ATS changes versus single-signal systems

| Comparison | Metric | Absolute Δ | Relative Δ vs baseline |
| --- | --- | --- | --- |
| Combined ATS − Direct semantic similarity | P@1 | +0.00 pp | +0.00% |
| Combined ATS − Direct semantic similarity | P@3 | +0.00 pp | +0.00% |
| Combined ATS − Direct semantic similarity | P@5 | +0.00 pp | +0.00% |
| Combined ATS − Direct semantic similarity | judged_Recall@1 | +0.00 pp | +0.00% |
| Combined ATS − Direct semantic similarity | judged_Recall@3 | +0.00 pp | +0.00% |
| Combined ATS − Direct semantic similarity | judged_Recall@5 | +0.00 pp | +0.00% |
| Combined ATS − Direct semantic similarity | judged_Recall@10 | +0.00 pp | +0.00% |
| Combined ATS − Direct semantic similarity | MRR_full | +0.00 pp | +0.00% |
| Combined ATS − Direct semantic similarity | NDCG@5 | -0.25 pp | -0.26% |
| Combined ATS − Direct semantic similarity | MAP_full | -2.83 pp | -2.87% |
| Combined ATS − Pairwise TF-IDF similarity | P@1 | +0.00 pp | +0.00% |
| Combined ATS − Pairwise TF-IDF similarity | P@3 | +0.00 pp | +0.00% |
| Combined ATS − Pairwise TF-IDF similarity | P@5 | +0.00 pp | +0.00% |
| Combined ATS − Pairwise TF-IDF similarity | judged_Recall@1 | +0.00 pp | +0.00% |
| Combined ATS − Pairwise TF-IDF similarity | judged_Recall@3 | +0.00 pp | +0.00% |
| Combined ATS − Pairwise TF-IDF similarity | judged_Recall@5 | +0.00 pp | +0.00% |
| Combined ATS − Pairwise TF-IDF similarity | judged_Recall@10 | +0.00 pp | +0.00% |
| Combined ATS − Pairwise TF-IDF similarity | MRR_full | +0.00 pp | +0.00% |
| Combined ATS − Pairwise TF-IDF similarity | NDCG@5 | +0.12 pp | +0.12% |
| Combined ATS − Pairwise TF-IDF similarity | MAP_full | -0.36 pp | -0.37% |

### Recruiter paired bootstrap intervals

| Pair (left − right) | Metric | Mean Δ | 95% CI | jobs | Resamples | Seed |
| --- | --- | --- | --- | --- | --- | --- |
| semantic only minus tfidf only | MRR_full | +0.00 pp | [+0.00, +0.00] pp | 5 | 2000 | 20261212 |
| semantic only minus tfidf only | NDCG@5 | +0.37 pp | [-5.58, +5.34] pp | 5 | 2000 | 20261212 |
| semantic only minus tfidf only | MAP_full | +2.48 pp | [-2.57, +10.00] pp | 5 | 2000 | 20261212 |
| semantic only minus production combined ats | MRR_full | +0.00 pp | [+0.00, +0.00] pp | 5 | 2000 | 20261212 |
| semantic only minus production combined ats | NDCG@5 | +0.25 pp | [-0.79, +1.54] pp | 5 | 2000 | 20261212 |
| semantic only minus production combined ats | MAP_full | +2.83 pp | [-1.50, +10.00] pp | 5 | 2000 | 20261212 |
| tfidf only minus production combined ats | MRR_full | +0.00 pp | [+0.00, +0.00] pp | 5 | 2000 | 20261212 |
| tfidf only minus production combined ats | NDCG@5 | -0.12 pp | [-4.84, +6.05] pp | 5 | 2000 | 20261212 |
| tfidf only minus production combined ats | MAP_full | +0.36 pp | [+0.00, +1.07] pp | 5 | 2000 | 20261212 |

Recruiter intervals resample only five job queries, so they are highly uncertain; most of the NDCG/MAP intervals span zero. Do not infer hiring accuracy or selection validity.

## FAISS exact-cosine consistency

- Top-five set agreement: **15/15** profiles.
- Top-five ranking-order agreement: **15/15** profiles.
- Matched top-five similarity score absolute difference: mean **0.002619**, maximum **0.004995** points on the recorded 0–100 scale. FAISS scores are recorded to two decimals while the exact oracle retains floats; the maximum observed difference (0.004995) is below 0.005 points, matching the rounding precision.
- The oracle checks index math/order only; it is not another relevance system. The frozen index is exact `IndexFlatIP`. Evaluation sorting resolves tied scores by stable source ordinal; no tie-adjusted ranks were used.

## Retrieval latency and resource observations

These timings were saved in the frozen recommendation provenance from the local Windows 11 / CPython 3.12 setup, not rerun during the score-only operation. Each system has **300** warm timed calls (15 profiles × 20) after **five warmups per profile**.

| System | Warm P50 | Warm P95 | Timed calls | Warmups/profile |
| --- | --- | --- | --- | --- |
| A · Production TF-IDF | 670.958 ms | 796.127 ms | 300 | 5 |
| B · Production Sentence Transformer + FAISS | 21.298 ms | 32.997 ms | 300 | 5 |
| C · Shared-clean-input TF-IDF | 337.487 ms | 458.137 ms | 300 | 5 |

- FAISS probe plus index-and-metadata load: 20909.132 ms. This includes a probe child process and index/metadata loading; it is not pure index-open time.
- Cached model load, downloads disabled: 441.864 ms.
- Index bytes: 3,497,517; metadata bytes: 8,362,079.
- RSS: before index 529,272,832 bytes; after index 546,426,880; after model 570,179,584.

FAISS P95 is approximately 24.13× lower than production TF-IDF (95.86% reduction). Both TF-IDF paths fit vectorizers during retrieval; precomputed TF-IDF implementations may have different performance. These are local retrieval microbenchmarks, not end-to-end request latency. They exclude HTTP, DB, parsing, network, queueing and concurrency; no throughput or deployment capacity was measured.

## Representative failure analysis

### FAISS top-1 examples rated below relevant

| Query | Role | FAISS top 1 ID | Title | Grade |
| --- | --- | --- | --- | --- |
| Q01 | Backend development | job-1536 | Django Developer | 1 |
| Q04 | Java development | job-0623 | Java Developer | 1 |
| Q11 | Entry-level software engineering | job-1536 | Django Developer | 1 |
| Q13 | Network operations moving toward cloud | job-0283 | DevOps Engineer | 1 |
| Q15 | Cybersecurity | job-1777 | Machine Learning | 1 |

### Judged grade-2/3 items missed from FAISS top five

The bounded judgment pool is shown; this is not an exhaustive list of full-corpus false negatives.

| Query | Role | FAISS top-five miss ID | Title | Grade |
| --- | --- | --- | --- | --- |
| Q01 | Backend development | job-1555 | Django Developer | 3 |
| Q01 | Backend development | job-1965 | Backend Developer | 2 |
| Q02 | Frontend and JavaScript development | job-1725 | Backend Developer | 3 |
| Q02 | Frontend and JavaScript development | job-0109 | JavaScript Developer | 2 |
| Q03 | Full-stack development | job-0687 | Node js developer | 3 |
| Q03 | Full-stack development | job-0716 | Full Stack Developer | 3 |
| Q03 | Full-stack development | job-0004 | Full Stack Developer | 2 |
| Q03 | Full-stack development | job-0007 | JavaScript Developer | 2 |
| Q03 | Full-stack development | job-2193 | Node js developer | 2 |
| Q04 | Java development | job-0718 | Java Developer | 2 |
| Q04 | Java development | job-1316 | Java Developer | 2 |
| Q04 | Java development | job-1541 | Node js developer | 2 |
| Q04 | Java development | job-1612 | Java Developer | 2 |
| Q05 | Django development | job-1426 | Django Developer | 3 |
| Q05 | Django development | job-1823 | Django Developer | 3 |
| Q05 | Django development | job-0206 | Django Developer | 2 |
| Q05 | Django development | job-0901 | Django Developer | 2 |
| Q05 | Django development | job-1977 | Django Developer | 2 |
| Q06 | Node.js development | job-1023 | Node js developer | 3 |
| Q06 | Node.js development | job-1617 | Node js developer | 3 |
| Q06 | Node.js development | job-0044 | Node js developer | 2 |
| Q06 | Node.js development | job-0308 | Full Stack Developer | 2 |
| Q06 | Node.js development | job-0687 | Node js developer | 2 |
| Q06 | Node.js development | job-1715 | Node js developer | 2 |

Q13 (“Network operations moving toward cloud”, mid-level) is a concrete miss: FAISS has P@5=0 on that profile and omits judged relevant items, including grade-3 items listed above. Q01 and Q11 place grade-1 items at rank one, showing semantic similarity can favor adjacent/general software language over owner-rated role fit. Q04/Q15 show cases where TF-IDF variants outperform FAISS; B's overall advantage over production TF-IDF does not hold for every profile. Possible causes include profile wording, title/description inconsistency, model representation, or ranking/scoring behavior. This dataset cannot identify which cause dominates; there is annotation uncertainty as well.

Recruiter examples: for RJ01, grade-3 candidate C05 ranks second under semantic-only and combined ATS but first under TF-IDF. For RJ02, combined ATS NDCG@5 is 0.974 versus semantic-only 1.000, and combined Recall@3 is 0.833 versus 1.000; the grade-3 candidate remains first. Across these five jobs the first relevant candidate is rank one for all systems; this very small complete matrix is not evidence of general screening quality.

## Limitations

1. Only 15 synthetic recommendation profiles and five synthetic recruiter jobs; coverage is narrow.
2. Labels were AI-assisted and owner-approved, without an independent second reviewer or adjudication study.
3. Results are visible and must not be reused as a fresh blind holdout after tuning.
4. Judged Recall is over the bounded reviewed pool, not all 2,277 corpus jobs; full-corpus recall is unavailable.
5. Recommendation role-stratified bootstrap is degenerate (one profile per role). Recruiter intervals have only five resampling units.
6. Results depend on frozen corpus, cached model revision, NLTK data, preprocessing behavior and environment; production does not pin the evaluated model revision.
7. The original application environment retains 27 reported dependency-pin mismatches. The first isolated-install hash mismatch was not reproduced, and its package-level root cause remains unidentified.
8. Warm retrieval latency does not measure cold starts, concurrency, service latency, or capacity.
9. Synthetic recruiter labels do not validate fairness, probability calibration, job performance prediction, or hiring accuracy.

## Qualified resume-ready claims

- “Built a reproducible frozen retrieval benchmark with 15 synthetic recommendation profiles and a complete 5×10 recruiter matrix, scoring 248 AI-assisted, owner-approved relevance judgments across recommendation and recruiter rankers.”
- “On this small synthetic owner-reviewed set, Sentence Transformer + FAISS achieved P@5 62.67% / NDCG@5 0.6208 versus production TF-IDF P@5 46.67% / NDCG@5 0.5357; a 15-profile sample and degenerate role-stratified intervals limit generalization.”
- “Validated FAISS top-five set and order against exact cosine on all 15 profiles; matched similarity score absolute error averaged 0.0026 points and maxed at 0.0050 points on a 0–100 scale.”
- “Measured warm local retrieval P50 of 21.30 ms for FAISS on 2,277 jobs / 384-dimensional vectors versus 670.96 ms for production TF-IDF, on Windows 11 / CPython 3.12; this is retrieval-only, not end-to-end production latency.”

Avoid unqualified claims about real-world accuracy, statistical significance, full-corpus recall, hiring accuracy, throughput, or general model superiority.

## Reproduction and linked artifacts

Use the isolated `%LOCALAPPDATA%\Temp\talentsync-phase2b-venv`; set `NLTK_DATA`, `HF_HOME`, `HF_HUB_OFFLINE=1`, and `TRANSFORMERS_OFFLINE=1`, then run the commands shown above. For annotation and environment methodology see [`PHASE2B_RETRIEVAL_EVALUATION.md`](../../docs/PHASE2B_RETRIEVAL_EVALUATION.md). Frozen score file: [`retrieval_metrics.json`](retrieval_metrics.json). Compact tables: [`PHASE2B_METRICS_SUMMARY.md`](PHASE2B_METRICS_SUMMARY.md).
