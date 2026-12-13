# Phase 2B.5 — Frozen retrieval benchmark metrics summary

**Run status:** scored_from_frozen_owner_approved_judgments
**Branch / source revision:** `eval/semantic-retrieval` at `cb0d9e842b41c66083e344dcc93999df13b3c220`
**Benchmark:** `talentsync-phase2b-retrieval-ranking-v1`
**No production code, dependencies, benchmark labels, ranking provenance, application database, or live provider was changed or accessed.**

## Reviewed labels and sample

- Recommendation judgments: 198 rows across 15 synthetic profiles; grade counts 0/1/2/3 = 23/74/66/35, grade ≥2 = 101.
- Recruiter judgments: 50 rows, complete 5 jobs × 10 synthetic candidates; grade counts 0/1/2/3 = 15/24/6/5, grade ≥2 = 11.
- Labels were AI-assisted and explicitly approved by the owner; there was no independent second reviewer. This is not real-world accuracy.
- Recommendation final CSV SHA-256: `dd3ad4497c201d69be2b2f0b7f7b2c5eda21d7da111460aae60374d0feda8a4b`. Recruiter final CSV SHA-256: `e4e91e4fafbb77f5145e7ee2888f75e006dc1764f1c7894f7c4907e52f34ea9a`. Both match their adjacent sidecars.

## Candidate recommendation metrics

All values are means across 15 profiles. Precision uses relevance grade ≥2. Judged Recall uses only the relevant items within the reviewed pool; it is not recall over all 2,277 corpus jobs. All three systems include 15 profiles for every metric; zero profiles were excluded for having no grade ≥2 judgments.

| System | P@1 | P@3 | P@5 | judged_coverage@5 | judged_Recall@5 | MRR@5 | NDCG@5 | HitRate@5 | Excluded queries |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A · Production TF-IDF | 46.67% | 51.11% | 46.67% | 100.00% | 31.60% | 59.33% | 53.57% | 86.67% | 0 |
| B · Production Sentence Transformer + FAISS | 66.67% | 62.22% | 62.67% | 100.00% | 46.65% | 78.33% | 62.08% | 93.33% | 0 |
| C · Shared-clean-input TF-IDF | 60.00% | 53.33% | 58.67% | 100.00% | 42.21% | 71.67% | 62.64% | 86.67% | 0 |

## Recruiter ranking metrics

All values are means over five synthetic jobs and ten candidates per job. Combined ATS uses the existing 40% semantic / 30% skill-overlap / 30% heuristic-quality formula; the displayed ATS score is a ranker score, not a probability or hiring-accuracy estimate.

| Ranking system | P@1 | P@3 | P@5 | judged_Recall@1 | judged_Recall@3 | judged_Recall@5 | judged_Recall@10 | MRR_full | NDCG@5 | MAP_full |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Direct semantic similarity | 100.00% | 53.33% | 40.00% | 73.33% | 90.00% | 96.67% | 100.00% | 100.00% | 97.44% | 98.67% |
| Pairwise TF-IDF similarity | 100.00% | 53.33% | 40.00% | 73.33% | 90.00% | 96.67% | 100.00% | 100.00% | 97.07% | 96.19% |
| Production combined ATS ranking | 100.00% | 53.33% | 40.00% | 73.33% | 90.00% | 96.67% | 100.00% | 100.00% | 97.19% | 95.83% |

## Comparative deltas

| Comparison | Metric | Absolute difference | Relative change vs baseline |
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

| Comparison | Metric | Absolute difference | Relative change vs baseline |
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

## Uncertainty and interpretation

Recommendation paired differences use the frozen role-stratified paired bootstrap (2,000 resamples, seed `20261212`). The 15 profiles have 15 distinct target-role strata with one profile each. Consequently, every resample contains the same profile in each stratum and the recommendation percentile intervals collapse to the observed paired difference. These intervals do not quantify meaningful sampling uncertainty and must not be read as significance evidence.

Recruiter intervals resample only five synthetic job queries and are highly uncertain. See the full report for the interval tables and per-query/per-job breakdowns. Do not tune to or treat these now-visible held-out judgments as a fresh blind test.

### Exploratory unstratified recommendation sensitivity (not preregistered)

The same 15 paired query results were bootstrapped without role stratification (2,000 resamples, seed `20261212`, lexicographically sorted query IDs, percentile 95% intervals):

| Pair (left − right) | Metric | Mean Δ | Exploratory 95% CI |
|---|---|---:|---:|
| A TF-IDF − B FAISS | P@5 | -16.00 pp | [-33.33, +2.67] pp |
| A TF-IDF − B FAISS | NDCG@5 | -8.51 pp | [-23.94, +7.79] pp |
| A TF-IDF − C shared-clean TF-IDF | P@5 | -12.00 pp | [-20.00, -2.67] pp |
| A TF-IDF − C shared-clean TF-IDF | NDCG@5 | -9.07 pp | [-16.44, -2.07] pp |
| B FAISS − C shared-clean TF-IDF | P@5 | +4.00 pp | [-10.67, +18.67] pp |
| B FAISS − C shared-clean TF-IDF | NDCG@5 | -0.56 pp | [-13.41, +13.16] pp |

This is exploratory, not a replacement for the degenerate preregistered intervals, and does not establish real-world statistical significance. The separately saved preregistered output is unchanged. A read-only recomputation matched its scores and point differences; bootstrap interval endpoints are excluded from bytewise-value comparison because set iteration made some pre-existing recruiter bounds vary across processes. The new sensitivity helper sorts query IDs for deterministic sampling. See `exploratory_bootstrap_sensitivity.json`.

## Latency and exact-index check

Frozen local Windows 11 / CPython 3.12 observations: warm retrieval P50/P95 were A TF-IDF **670.96/796.13 ms**, B FAISS **21.30/33.00 ms**, and C shared-clean TF-IDF **337.49/458.14 ms** (300 calls/system; five warmups per profile). FAISS and exact cosine agreed on top-five set and order for **15/15** profiles. Across the matched top-five scores, mean absolute score difference was **0.00262** and maximum was **0.00500** on the recorded 0–100 score scale. That is approximately 24.13× lower P95 latency (95.86% reduction). Both TF-IDF implementations fit vectorizers during retrieval, so an optimized precomputed TF-IDF path may differ. These are local retrieval-only measurements, not end-to-end service latency or concurrency capacity.

## Reproduction

Using the isolated `%LOCALAPPDATA%\Temp\talentsync-phase2b-venv` environment, set `NLTK_DATA`, `HF_HOME`, `HF_HUB_OFFLINE=1`, and `TRANSFORMERS_OFFLINE=1`, then run:

```powershell
& (Join-Path $evalVenv 'Scripts\python.exe') tests\evaluate_retrieval_benchmark.py --check-environment
& (Join-Path $evalVenv 'Scripts\python.exe') -m pytest tests\test_retrieval_benchmark_metrics.py -q
& (Join-Path $evalVenv 'Scripts\python.exe') -m pytest -q tests\test_skill_extraction.py tests\test_evaluate_skill_extraction_benchmark.py
& (Join-Path $evalVenv 'Scripts\python.exe') tests\verify_retrieval_frozen_metrics.py
& (Join-Path $evalVenv 'Scripts\python.exe') tests\evaluate_retrieval_bootstrap_sensitivity.py
```

The recorded gates were: environment check exit 0 (210 exact pins matched, `pip check` clean); focused evaluator correctness suite **19 passed** (3 new Phase 2B tests; final rerun 6.49s); focused FAISS/index reliability regressions **5 passed, 29 deselected** in 49.40s; preceding Phase 2B.4 deterministic extraction regression suite: **67 passed** in 28.21s (five non-blocking SWIG deprecation warnings; not rerun in Phase 2B.5 because no NLP/application behavior changed); frozen metrics verification exit 0; exploratory bootstrap command exit 0. The three new evaluator tests verify deterministic unstratified intervals, missing frozen CSV/sidecar rejection, and read-only metric recomputation. No model download or provider call occurred. Full methodology, complete tables, confidence intervals, errors, and limitations: [`PHASE2B_FULL_RESULTS.md`](PHASE2B_FULL_RESULTS.md).
