# Phase 2B: Semantic Retrieval and Ranking Evaluation

## Status

This document records the completed Phase 2B frozen relevance evaluation. It describes pool preparation, owner-reviewed labels, scoring methodology, environment, and reproduction. Results were generated from the reviewed frozen files; the evaluated rankings and labels must not be changed in place. The validated evaluation environment is isolated under `%LOCALAPPDATA%\Temp\talentsync-phase2b-venv`; the application `.venv` was left unchanged.

The benchmark uses only hand-authored fictional profiles and job descriptions plus the frozen public sample-job corpus. It does not use uploaded resumes, production data, the application database, or live AI providers.

## Frozen inputs and corpus

- `tests/data/phase2b/query_profiles.json`: 15 synthetic candidate profiles. They were authored before system outputs, independently of the job corpus, and are not copied from resumes or optimized against rankings.
- `tests/data/phase2b/recruiter_jobs.json`: 5 synthetic job descriptions with explicit requirements.
- `tests/data/phase2b/recruiter_candidates.json`: 10 synthetic candidate IDs mapped to profiles Q01–Q10.
- Recruiter ranking evaluation is a complete 5 × 10 matrix: 50 judgments.
- `datasets/jobs.csv`: 2,277 rows; SHA-256 is frozen in `evaluation_results/phase2b/corpus_manifest.json`.
- The shipped FAISS index is `IndexFlatIP` with 2,277 normalized 384-dimensional vectors. Its file and metadata hashes are recorded in the corpus manifest.
- Exact duplicate job-description text is retained in system provenance but collapsed to one judgment per query in recommendation worksheets. The stable job IDs are row ordinals and are meaningful only with the frozen corpus hash.
- The corpus audit found 2,264 unique descriptions, i.e. 13 repeated entries beyond the first. This is a corpus property, not a model metric.

The final recommendation review contains 198 unique query-description judgments: the complete A/B/C top-five union plus 30 predeclared title-based anchor candidates (some overlap the union). All distinct system top-five description groups are represented. The final recruiter review contains all 50 pairs. Original blinded worksheets remain preserved; approved labels are in separate `*_review_final.csv` files and system IDs, scores and pool source remain in separate provenance JSON files. Exact cosine agreed with FAISS on the top-five set and order for 15/15 profiles; this is an index correctness check, not relevance evidence.

`IndexFlatIP` performs exact inner-product comparisons against stored vectors. Query work scales as O(Nd) for N vectors of dimension d, or O(N) at fixed dimension. The [retrieval guide](../retrieval/README.md#complexity-and-measured-observations) now removes unsupported O(log n), guaranteed sub-millisecond, and million-job scalability claims. No production-scale capacity test was performed.

The synthetic input checksums and corpus/index/model-cache fingerprints are stored in `evaluation_results/phase2b/corpus_manifest.json`. The model name is `all-MiniLM-L6-v2`; the local cached revision was observed as `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. The application does not pin that revision, so its presence is a benchmark environment precondition rather than a production guarantee. The checked-in manifest contains hashes and metadata only, not model weights.

## Systems and evaluation design

### Candidate recommendations

For each of the 15 profiles, the preparation tool is designed to collect the top five from:

1. A: production TF-IDF fallback on the query cleaned by the active production cleaner.
2. B: production Sentence Transformer + FAISS path.
3. C: TF-IDF fit over the same active-cleaned query and corpus, to control the preprocessing difference between production paths.
4. D: exact cosine computed from FAISS vectors, used only as an index-correctness oracle; it is not a relevance system.

During preparation, the human review pool was the union of A/B/C results with exact-description duplicates collapsed per query, plus the predeclared title anchors. The blinded worksheet excluded system, rank, scores, and pool provenance. The final reviewed files preserve those IDs and add owner-approved labels; system rankings remain in separate provenance files.

### Recruiter ranking

Each of five fictional jobs is compared with ten synthetic candidate profiles. Three complete rankings are retained for later comparison: direct semantic similarity, TF-IDF similarity, and the existing production combined ATS ranker. The production combination uses the application's existing score components; this benchmark does not change them. Preferred skills are displayed but are not given score credit by the existing formula. The 50-pair review sheet contains no ranking or score output.

### Review and metrics

The owner reviewed every prepared pool row using grades 0–3: 0 irrelevant, 1 weak/adjacent, 2 relevant, and 3 highly relevant. Judge evidence in the text, not title alone: role alignment, demonstrated (not merely listed) essential skills, responsibility/seniority fit, and important requirement gaps. A grade 3 should show a close role and responsibility match with strong evidence for essential requirements and compatible level; grade 2 means a relevant role with meaningful evidence but some gaps; grade 1 means transferable or adjacent experience without enough evidence for the target role; grade 0 means little demonstrated relevance. A missing requirement can lower relevance even when the title matches. Do not infer skills or years that are not stated. The preregistered title anchors are candidate samples only and do not carry a grade.

For recruiter pairs, apply the same evidence rules to the job’s stated required skills and responsibility level; preferred skills are secondary and cannot compensate for missing essential requirements. Compare all ten candidates for each job independently of any system ranking. Randomized display IDs obscure source pair ordering; use job/candidate IDs only to keep each item associated with its text. Mark a row `approved` only after review. This is owner review, not independent double annotation. Keep system outputs and scores out of the review worksheet. Freeze each completed CSV by writing a matching `.sha256` sidecar after the review is final. The evaluator refuses to score a missing, modified, incomplete, or unapproved file.

Recommendation comparisons report P@1/3/5, judged coverage@5, judged Recall@5, MRR@5, NDCG@5, and HitRate@5. Judged recall is recall over the frozen judged pool, not over all 2,277 jobs. Unjudged results count as grade 0 for conservative ranking metrics; judged coverage is reported alongside them. Binary metrics use grade ≥2. Recall, MRR, and MAP are excluded for queries with no grade-2-or-3 judgments. NDCG uses graded gain `2^grade - 1`, so a grade-1 judgment contributes weak gain; NDCG is excluded only when all judged grades are 0. Excluded-query counts are reported per metric. Duplicate descriptions cannot receive repeated credit. The preregistered paired confidence intervals use 2,000 query-level resamples (seed 20261212), stratified by target role for recommendations. Since each of 15 target-role strata contains one query, these intervals collapse to the observed differences and do not provide meaningful uncertainty or statistical-significance evidence. The separately stored unstratified sensitivity bootstrap is exploratory and does not replace the preregistered results.

Recruiter metrics include P@1/3/5, judged Recall@1/3/5/10, full-ranking MRR, NDCG@5, and MAP for the fully judged ten-candidate list. Recruiter bootstrap intervals resample only five synthetic job queries and are consequently highly uncertain; report that limitation with any result. These synthetic judgments are engineering evidence, not real-world hiring or retrieval accuracy.

Latency provenance contains five warmups and 20 timed calls per profile for A/B/C: 300 timed calls per system. Warm P95 was 796.127 ms for production TF-IDF, 32.997 ms for FAISS, and 458.137 ms for shared-clean-input TF-IDF. FAISS was about 24.13× lower than production TF-IDF on P95 (95.86% reduction) in this local Windows 11 / CPython 3.12 retrieval-only microbenchmark. This is not end-to-end latency or production capacity. Both TF-IDF baselines fit vectorizers during retrieval; precomputed implementations may have different latency. Model downloads were disabled.

## Final measured results

The frozen recommendation results are: production TF-IDF P@5 46.67%; production Sentence Transformer + FAISS P@5 62.67% (+16.00 percentage points, +34.29% relative); shared-clean-input TF-IDF P@5 58.67%. FAISS NDCG@5 was 62.08%, versus 62.64% for shared-clean-input TF-IDF; FAISS HitRate@5 was 93.33%, and Judged Recall@5 was 46.65% over the reviewed pool, not the full corpus. There were 15 synthetic profiles and 198 approved pooled judgments over 2,277 indexed job descriptions represented by 384-dimensional vectors.

The recruiter set contains five synthetic jobs and ten candidates per job (50 complete pairwise judgments). Combined ATS P@1 was 100%, NDCG@5 97.19%, and MAP 95.83%. Semantic-only was higher on NDCG@5 (97.44%) and MAP (98.67%); combined ATS did not outperform semantic-only in MAP. Each synthetic job includes a particularly strong specialist candidate.

FAISS and exact cosine top-five set and order agreed on 15/15 profiles. The evaluation model revision was recorded as `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, but production does not pin it. The original app `.venv` still has 27 dependency mismatches. An initial isolated-install hash mismatch was not reproduced, and its package-level cause remains unidentified.

The preregistered recommendation intervals are degenerate because each target-role stratum contains one of the 15 profiles. The report includes a separate exploratory unstratified paired bootstrap over the same frozen per-query outputs (15 paired profiles, 2,000 resamples, seed `20261212`, percentile 95% intervals). These exploratory intervals are sensitivity information only; neither interval analysis establishes real-world statistical significance or generalizes beyond this small synthetic set. Q13 is a material FAISS miss (P@5=0); Q01 and Q11 have grade-1 top-ranked items.

The original preregistered interval output is preserved. The pre-existing bootstrap helper iterates a set intersection, so seeded recruiter interval endpoints can vary slightly between Python processes even while all score tables and point differences match. The read-only verifier compares all saved values except those CI endpoints. The exploratory helper is separate and sorts query IDs before sampling to make its analysis deterministic.

See the [full report](../evaluation_results/phase2b/PHASE2B_FULL_RESULTS.md), [compact summary](../evaluation_results/phase2b/PHASE2B_METRICS_SUMMARY.md), and [exploratory interval JSON](../evaluation_results/phase2b/exploratory_bootstrap_sensitivity.json).

## Environment gate and reproduction

The validated isolated environment is CPython 3.12.10 on Windows x64 with zero exact-pin mismatches (PEP 440 normalized comparison) and `pip check` reporting no broken requirements. The original application `.venv` still has the previously reported 27 raw version mismatches and was not changed. NLTK stopwords and extracted WordNet are discoverable; the cleaner reports NLTK mode. All 2,277 indexed cleaned descriptions were checked against the active cleaner. The cached `all-MiniLM-L6-v2` revision matches the recorded fingerprint; offline model loading and FAISS retrieval smoke checks passed.

The evaluator can inspect readiness without loading model weights or running retrieval:

```powershell
$evalVenv = Join-Path $env:LOCALAPPDATA 'Temp\talentsync-phase2b-venv'
$env:NLTK_DATA = Join-Path $env:APPDATA 'nltk_data'
$env:HF_HOME = Join-Path $env:USERPROFILE '.cache\huggingface'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
& (Join-Path $evalVenv 'Scripts\python.exe') tests\evaluate_retrieval_benchmark.py --check-environment
```

Do not synchronize dependencies into the application `.venv`. The validated isolated environment is under the OS local temp directory, outside the repository:

```powershell
$evalVenv = Join-Path $env:LOCALAPPDATA 'Temp\talentsync-phase2b-venv'
py -3.12 -m venv $evalVenv
& (Join-Path $evalVenv 'Scripts\python.exe') -m pip install --disable-pip-version-check -r requirements.txt -r requirements-dev.txt
$env:NLTK_DATA = Join-Path $env:APPDATA 'nltk_data'
$env:HF_HOME = Join-Path $env:USERPROFILE '.cache\huggingface'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
& (Join-Path $evalVenv 'Scripts\python.exe') tests\evaluate_retrieval_benchmark.py --check-environment
```

The successful installation checked 210 exact pins and found zero mismatches; `pip check` reported no broken requirements. The earlier first-attempt hash error was not reproduced, but its package could not be identified from the truncated log. A targeted no-cache `tifffile==2026.11.26` download from official PyPI matched the PyPI-published SHA-256, and no integrity/TLS checks were bypassed. The full install used standard pip hash verification. It downloaded large wheels including Torch 2.13.0 (122.1 MB), OpenCV headless (47.8 MB), and PyArrow (27.4 MB); total transfer size was not separately measured. The model cache already exists locally (about 91.6 MB by the recorded cache-file total), and NLTK assets are available locally. Offline flags prevent model downloads during evaluation.

To reproduce pool generation after confirming readiness, run:

```powershell
& (Join-Path $evalVenv 'Scripts\python.exe') tests\evaluate_retrieval_benchmark.py --prepare-recommendations
& (Join-Path $evalVenv 'Scripts\python.exe') tests\evaluate_retrieval_benchmark.py --prepare-recruiter-pool
```

Reviewers receive `tests/data/phase2b/recommendation_review.csv` and `tests/data/phase2b/recruiter_review.csv`; the system-labelled pool provenance remains in `evaluation_results/phase2b/`. After owner review, save the reviewed files as `recommendation_review_final.csv` and `recruiter_review_final.csv`, mark every row approved, and create adjacent `.sha256` sidecars. Only then, after verifying those checksums, run:

```powershell
& (Join-Path $evalVenv 'Scripts\python.exe') tests\evaluate_retrieval_benchmark.py --score-reviewed --confirm-frozen
& (Join-Path $evalVenv 'Scripts\python.exe') tests\verify_retrieval_frozen_metrics.py
& (Join-Path $evalVenv 'Scripts\python.exe') tests\evaluate_retrieval_bootstrap_sensitivity.py
```

The evaluator metric tests require no model, provider, or database. Standard CI runs `python -m pytest tests`, so these new tests are collected there. The Phase 2B.5 local run passed 19 focused evaluator tests (three new tests), five focused FAISS/index reliability regressions, frozen-score verification, and the exploratory bootstrap command. The preceding Phase 2B.4 run passed 67 deterministic extraction regressions; they were not rerun because Phase 2B.5 changed no NLP or application behavior. The first unstratified interval helper is tested against a fixed hand-calculated fixture. The five FAISS/index checks covered probe fallback, metadata mismatch, missing-index status, shipped-index validity, and cleaning consistency (49.40s, five non-blocking SWIG deprecation warnings). Run the focused tests independently:

```powershell
$evalVenv = Join-Path $env:LOCALAPPDATA 'Temp\talentsync-phase2b-venv'
& (Join-Path $evalVenv 'Scripts\python.exe') -m pytest tests\test_retrieval_benchmark_metrics.py -q
& (Join-Path $evalVenv 'Scripts\python.exe') -m pytest -q tests\test_skill_extraction.py tests\test_evaluate_skill_extraction_benchmark.py
& (Join-Path $evalVenv 'Scripts\python.exe') tests\verify_retrieval_frozen_metrics.py
& (Join-Path $evalVenv 'Scripts\python.exe') tests\evaluate_retrieval_bootstrap_sensitivity.py
```

## Outputs and safeguards

- `evaluation_results/phase2b/environment_report.json`: exact versions for the isolated environment, pin audit, NLTK/model/index fingerprint and safety scope.
- `evaluation_results/phase2b/recommendation_pool_provenance.json`: system rankings, anchor provenance, exact-cosine oracle checks, latency and memory observations; created only by recommendation pool preparation.
- `evaluation_results/phase2b/recruiter_pool_provenance.json`: system candidate rankings; created only by recruiter pool preparation.
- `tests/data/phase2b/recommendation_review.csv`: shuffled, unscored pooled recommendation worksheet; created only by recommendation pool preparation.
- `tests/data/phase2b/recruiter_review.csv`: shuffled, unscored 50-pair worksheet; can be prepared without running retrieval.
- `evaluation_results/phase2b/retrieval_metrics.json`: preregistered scoring results from frozen, hash-verified review files.
- `evaluation_results/phase2b/exploratory_bootstrap_sensitivity.json`: separate unstratified bootstrap sensitivity results computed from saved per-query metrics.
- `evaluation_results/phase2b/PHASE2B_FULL_RESULTS.md` and `PHASE2B_METRICS_SUMMARY.md`: final full and compact reports.

SHA-256 sidecars accompany the frozen synthetic inputs, configuration, manifest, environment report, generated worksheets, and provenance outputs. Do not edit a generated worksheet without treating it as a new reviewed artifact; final reviewed CSVs require fresh sidecars.

For annotation assistance, upload only `tests/data/phase2b/recommendation_review.csv`, `tests/data/phase2b/recruiter_review.csv`, and this methodology document. Do not upload the provenance JSON files because they disclose system IDs, ranks, and scores. Do not upload the resume dataset: it is unrelated and contains personal resume content.

No application database was read or written, no personal resume data was used, and no live provider call or model download occurred during scoring. The 248 labels were AI-assisted and explicitly owner-reviewed, with no independent second reviewer. The synthetic results are not real-world hiring or retrieval accuracy. Do not interpret ATS scores, cosine similarity, or exact-cosine agreement as relevance accuracy.

## Known limitations and environment notes

1. The initial sandboxed install hash mismatch is unresolved at package level because its full diagnostic output was truncated; it did not recur in the stable isolated install.
2. The NLTK cache initially contained `wordnet.zip` without the extracted `corpora/wordnet` directory expected by the application cleaner. The corpus has been extracted to the user data directory and lookup verified; the repository and dependencies were not changed for this repair.
3. The local Sentence Transformer cache is present, but the application does not pin the model revision. This benchmark records the observed revision; a different cache/revision invalidates direct comparisons.
4. The labeled recommendation pool is incomplete by design. Judged Recall is not full-corpus recall, and any generated metrics depend on synthetic owner judgments.
5. There is no independent second reviewer, production-scale concurrency test, or external relevance ground truth. Each of five synthetic recruiter jobs has one particularly strong specialist candidate, limiting task difficulty.
6. The production app does not pin the evaluated model revision. The application virtual environment still has 27 reported dependency-pin mismatches. The first isolated-install hash mismatch root cause remains unknown; it was not reproduced in the validated isolated environment.
7. Combined ATS did not outperform semantic-only on this sample's MAP (95.83% vs 98.67%). Shared-clean-input TF-IDF slightly exceeded FAISS on NDCG@5 (62.64% vs 62.08%). Q13 had zero FAISS P@5; Q01 and Q11 had grade-1 top-ranked jobs.

## Safe improvement backlog (not part of this evaluation)

- Measure whether recommendation pools overrepresent a small number of role families; report per-role results without tuning to this small set.
- Add independently reviewed judgments or a second annotator and adjudication protocol before making stronger quality claims.
- Evaluate cold process startup and concurrent request throughput separately from in-process warm search timings.
- Pin and verify the embedding model revision in a future planned change, not as part of this benchmark preparation.
- Investigate the Q13 network-operations-to-cloud miss, Q01/Q11 weak first ranks, and possible title-description inconsistencies with new independently reviewed cases; do not tune to the visible labels.
- Add broader synthetic profiles only after the current labels and results are frozen; do not recycle this visible set as a blind holdout.
