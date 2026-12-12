# Phase 2A — Frozen skill extraction benchmark results

Status: **evaluated**. Evaluator: deterministic production extraction pipeline with `enable_llm=False`; no network or paid provider calls.

## Reproduction and provenance

- Branch/base: `eval/skill-extraction`, based on validated main `f47af9c7715014bc2ea1a1c2ac74214ccaa8bce4`.
- Python: 3.12.10, 64-bit CPython; platform: Windows 11 x64.
- Frozen JSON SHA-256: `59c5233492bea6be2b6716a9c001b101d970528f32506239f3900fcbfe064b2e`.
- Reviewed CSV SHA-256: `cd050dffb85c4d4c24b22b5bc8425dd51c1f50a8b10faf853f9fb27300d5a4cc`.
- Annotation: synthetic excerpts; AI-assisted labels explicitly reviewed and approved by the project owner; extractor outputs were not consulted; no independent second annotator or agreement statistic; held-out candidates are taxonomy-aware and not a blind external test set.
- Exact commands and measured wall time: `.\.venv\Scripts\python.exe tests/evaluate_skill_extraction_benchmark.py --confirm-frozen --json` (exit 0, 0.702 s) and ` .\.venv\Scripts\python.exe tests/evaluate_skill_extraction_benchmark.py --confirm-frozen --markdown` (exit 0, 0.820 s). Times are this local run only and include evaluator startup.

## Benchmark composition

| Property | Measured count | Method / limitation |
|---|---:|---|
| Reviewed examples | 100 | unique IDs; all status `reviewed` |
| Development candidates | 20 | proposal partitions; not a conventional train/dev split |
| Held-out candidates | 80 | not independently authored or blind |
| Categories | 10 × 10 | balanced by evaluation category |
| Difficulty | 26 easy, 43 medium, 31 hard | reviewer-authored tags |
| Supported label instances | 201 | unique canonical labels per excerpt |
| Distinct supported canonical labels | 133 | across this challenge set |
| Canonical taxonomy targets | 243 | current normalizer taxonomy |
| Alias/surface mappings | 34 | reviewed surface-to-canonical occurrences |
| Unsupported concept instances | 16 | separate taxonomy coverage, not extractor FNs |
| Acceptable-alternative labels | 0 | no cases use the FP-suppression allowance |
| Negative examples | 17 | reviewed gold set empty |
| Positive examples | 83 | reviewed gold set non-empty |
| Ambiguity-tagged examples | 9 | tag count; ambiguity false-alarm rate below |

## Primary results by partition

The metric protocol is set-based per excerpt: TP = predicted ∩ reviewed; FN = reviewed − predicted; FP = predicted − reviewed − acceptable. Exact-set match remains strict against reviewed labels. Acceptable alternatives suppress FP only and do not satisfy a missing gold label; report interpretation accordingly.

| Cases | TP | FP | FN | Micro P | Micro R | Micro F1 | Macro F1 | Exact-set rate |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 189 | 7 | 12 | 0.9643 | 0.9403 | 0.9521 | 0.8983 | 0.8300 |

| Partition | Cases | TP | FP | FN | Micro P | Micro R | Micro F1 | Macro P | Macro R | Macro F1 | Exact set | Exact 95% Wilson | Negatives | False alarms | False-alarm rate | False-alarm 95% Wilson | Partial correct | Completely missed positive |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|
| Development candidate | 20 | 42 | 1 | 1 | 0.9767 | 0.9767 | 0.9767 | 0.9474 | 0.9298 | 0.9368 | 18/20 (0.9000) | [0.698966, 0.972134] | 2 | 1 | 0.5000 | [0.094531, 0.905469] | 1 | 0 |
| Held-out candidate | 80 | 147 | 6 | 11 | 0.9608 | 0.9304 | 0.9453 | 0.9238 | 0.8681 | 0.8879 | 65/80 (0.8125) | [0.713417, 0.882947] | 15 | 5 | 0.3333 | [0.151763, 0.582865] | 10 | 0 |

“Partial correct” means a non-exact positive excerpt with at least one gold/predicted overlap. “Completely missed positive” means a positive excerpt with zero predicted skills. These are case counts, not per-skill counts.

### Confidence intervals

- Overall excerpt-level exact-set accuracy: [0.74452, 0.891064] (95% Wilson interval).
- Development exact-set accuracy: [0.698966, 0.972134].
- Held-out exact-set accuracy: [0.713417, 0.882947].
- Overall negative false-alarm rate: [0.173097, 0.586996] (95% Wilson interval).
- Development negative false-alarm rate: [0.094531, 0.905469].
- Held-out negative false-alarm rate: [0.151763, 0.582865].
- Excerpt bootstrap (2,000 resamples, seed 20261212) overall percentile 95% intervals: precision [0.935294, 0.985849], recall [0.902913, 0.971292], f1 [0.926582, 0.973747], macro_f1 [0.841569, 0.949813]. Resampling unit is excerpt; micro P/R/F1 and active-example macro F1 are calculated per resample. These intervals characterize this synthetic sample, not real-world generalization.

## Robustness slices

### Difficulty

| Difficulty | Cases | TP | FP | FN | Micro P | Micro R | Micro F1 | Exact set |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| easy | 26 | 63 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 26/26 (1.0000) |
| hard | 31 | 30 | 6 | 5 | 0.8333 | 0.8571 | 0.8451 | 21/31 (0.6774) |
| medium | 43 | 96 | 1 | 7 | 0.9897 | 0.9320 | 0.9600 | 36/43 (0.8372) |

### Evaluation category

| Category | Cases | TP | FP | FN | Micro P | Micro R | Micro F1 | Exact set |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ai_ml | 10 | 17 | 2 | 0 | 0.8947 | 1.0000 | 0.9444 | 8/10 (0.8000) |
| aliases_multiterm | 10 | 27 | 1 | 5 | 0.9643 | 0.8438 | 0.9000 | 6/10 (0.6000) |
| ambiguous_negative_oov_noise | 10 | 1 | 1 | 0 | 0.5000 | 1.0000 | 0.6667 | 9/10 (0.9000) |
| cloud_devops | 10 | 25 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 10/10 (1.0000) |
| context_projects | 10 | 22 | 2 | 0 | 0.9167 | 1.0000 | 0.9565 | 8/10 (0.8000) |
| data_bi | 10 | 19 | 1 | 1 | 0.9500 | 0.9500 | 0.9500 | 8/10 (0.8000) |
| databases | 10 | 18 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 10/10 (1.0000) |
| frameworks_apis | 10 | 26 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 | 10/10 (1.0000) |
| programming_languages | 10 | 18 | 0 | 5 | 1.0000 | 0.7826 | 0.8780 | 5/10 (0.5000) |
| security_testing_tools | 10 | 16 | 0 | 1 | 1.0000 | 0.9412 | 0.9697 | 9/10 (0.9000) |

### Negative, ambiguity, aliases, and taxonomy coverage

- Negative examples: 6/17 produced any prediction (case-level false-alarm rate 0.3529; Wilson 95% [0.173097, 0.586996]).
- Ambiguity-tagged subset: 1/9 false alarms among 9 tagged excerpts (case-level 0.1111; Wilson 95% [0.019891, 0.435]). One false positive was AWS in the American Welding Society context.
- Normalizer mapping coverage: 26/34 reviewed surface/canonical pairs (0.7647). This checks `normalize_skill(surface)` only; it does not prove that the extractor matched that surface or that alias was the cause of a case-level prediction.
- Unsupported concepts: 16 reviewed occurrences, all outside the 243-target taxonomy. They were not included as extraction gold/FN; taxonomy coverage is 201/(201 + 16) = 0.9263, occurrence-weighted for this authored sample only.
- Per-skill metrics are included in the machine-readable report only for labels with at least five gold excerpt supports; no population inference is warranted.

## Complete error inventory

The following table includes every non-exact excerpt (the union of false-positive and false-negative example records), separated by partition. Cause notes are evidence-informed hypotheses from the excerpt and observed output, not causal tracing of regex internals.

### Development Candidate

| ID | Difficulty | Original excerpt | Expected | Predicted | FP | FN | Unsupported concepts | Interpretation to investigate |
|---|---|---|---|---|---|---|---|---|
| syn_072 | medium | CI / CD ran in GitHub Actions; Docker built the release image. | CI/CD, Docker, GitHub Actions | Docker, GitHub Actions | ∅ | CI/CD | ∅ | Spaced “CI / CD” surface was not recognized; adjacent Docker/GitHub Actions were recognized. |
| syn_091 | hard | Membership in the American Welding Society (AWS) covered safety courses; no cloud services are described. | ∅ | AWS | AWS | ∅ | ∅ | AWS denotes American Welding Society in context, but was extracted as cloud AWS. |
### Heldout Candidate

| ID | Difficulty | Original excerpt | Expected | Predicted | FP | FN | Unsupported concepts | Interpretation to investigate |
|---|---|---|---|---|---|---|---|---|
| syn_004 | hard | Built a Swift package and a Java service; 'go' in the note means proceed. | Java, Swift | Java | ∅ | Swift | ∅ | Swift surface was missed; adjacent quoted ordinary-word Go may interact with short-token matching. |
| syn_006 | medium | Migrated scripts from Perl to Ruby, then ported a loop to C. | C, Perl, Ruby | Perl, Ruby | ∅ | C | ∅ | C was missed in a punctuation-separated C / C++ list. |
| syn_007 | hard | Used R for statistics and MATLAB for signal processing. | MATLAB, R | MATLAB | ∅ | R | Signal Processing, Statistics | Short alias R was missed; Statistics and Signal Processing are OOV concepts by annotation. |
| syn_008 | medium | Embedded C firmware uses Lua and is compiled with GCC. | C, Lua | Lua | ∅ | C | Embedded Systems, GCC | C was missed in “Embedded C”; Embedded Systems and GCC are OOV concepts by annotation. |
| syn_010 | hard | A flattened skills line says C / C++ and Objective-C. | C, C++ | C++ | ∅ | C | Objective-C | C was suppressed beside C++ in a flattened C / C++ list; Objective-C is OOV. |
| syn_045 | hard | The roadmap discusses generative AI; no model was implemented. | ∅ | Generative AI | Generative AI | ∅ | ∅ | Generative AI was mentioned as a roadmap topic, not implemented capability. |
| syn_049 | hard | The report uses ML in uppercase; a nearby recipe lists 5 ml. | ∅ | Machine Learning | Machine Learning | ∅ | ∅ | “ML” appears both as uppercase abbreviation and lowercase milliliter unit; case/context disambiguation failed. |
| syn_058 | hard | Snowflake Studio is a photography company in this excerpt. | ∅ | Snowflake | Snowflake | ∅ | ∅ | Snowflake is a company name in photography context, not the data platform. |
| syn_059 | medium | Built pipelines with Apache Flink and transformations in SQL. | Apache Flink, Data Pipelines, SQL | Apache Flink, SQL | ∅ | Data Pipelines | ∅ | Data Pipelines is a capability phrase not emitted although Apache Flink and SQL were recognized. |
| syn_063 | medium | Configured TLS and network security groups. | Network Security, SSL/TLS | Network Security | ∅ | SSL/TLS | ∅ | TLS is present, but SSL/TLS canonical skill was not emitted. |
| syn_075 | medium | Used C++17, .NET 8, and ASP.NET Core. | .NET, ASP.NET, C++ | .NET, ASP.NET | ∅ | C++ | ∅ | Version-attached C++17 was missed while .NET 8 and ASP.NET Core normalized. |
| syn_078 | medium | The project lists Node JS, Vue JS, and Next JS. | Next.js, Node.js, Vue.js | JavaScript, Node.js, Vue.js | JavaScript | Next.js | ∅ | “Next JS” was emitted as JavaScript and did not normalize to Next.js; Node JS and Vue JS did normalize. |
| syn_079 | hard | A flattened line reads C/C++, CI-CD, .NET Core, and SQL Server. | .NET, C, C++, CI/CD, Microsoft SQL Server | .NET, C++, Microsoft SQL Server | ∅ | C, CI/CD | ∅ | Punctuation variants C / C++ and CI-CD were missed; .NET Core and SQL Server normalized. |
| syn_086 | hard | Python occurs only in a project title; no further details are given. | ∅ | Python | Python | ∅ | ∅ | Python appears only in a project title with no evidence of use. |
| syn_089 | hard | A proposal says the team may adopt Kubernetes next year; it was not used. | ∅ | Kubernetes | Kubernetes | ∅ | ∅ | Kubernetes is a future proposal, not a technology used. |

## Historical benchmark comparison

The separate historical 17-example report recorded micro precision 98.7%, recall 100%, and F1 99.3% (75 TP, 1 FP, 0 FN, per existing documentation). It is not directly comparable: it is smaller, mixes six synthetic and eleven resume-corpus cases, has draft labels and prior inspection/selection exposure; this new set is 100 synthetic taxonomy-aware excerpts with owner-reviewed labels, broader balanced categories, and a different annotation/scoring protocol. Do not interpret the difference as model improvement or regression.

## Limitations and interpretation

- This is a synthetic, author-designed challenge benchmark with knowledge of the taxonomy/rules. The 80-case partition is named held-out candidate but is not an independently authored or blind test set; no tuning was done in this task.
- Annotation was AI-assisted and owner-approved, with no second independent reviewer, no inter-rater agreement, and no extractor outputs consulted. This is reviewed ground truth for this project exercise, not an independent gold standard.
- All values measure the deterministic regex-based production extraction entry point with LLM disabled; they do not measure Gemini, resume parsing, ranking, retrieval, or end-to-end hiring quality.
- Small subgroup counts yield wide intervals; 17 negative examples make false-alarm estimates especially uncertain.
- Alias coverage is normalizer lookup coverage, not extractor attribution. Unsupported OOV mentions are separated from extraction P/R/F1.
- Exact match is strict; acceptable labels suppress false positives but do not substitute for reviewed gold, per the documented protocol.
- No extraction rules, taxonomy, aliases, production code, dependencies, or public README claims were changed. No provider calls were made.

## Artifacts

- Full JSON report (includes every false-positive/false-negative excerpt, per-case metrics, per-skill support ≥5, category/difficulty/partition metrics and intervals): `evaluation_results/phase2a/skill_extraction_benchmark.json`.
- Evaluator compact `--markdown` output: `evaluation_results/phase2a/skill_extraction_benchmark_summary.md`.
- Frozen benchmark: `tests/data/skill_extraction_benchmark_proposal.json`; checksum sidecar: `tests/data/skill_extraction_benchmark_proposal.json.sha256`.
- Final reviewed source CSV retained unchanged: `tests/data/skill_extraction_benchmark_review_final.csv`.
