# Phase 2A — Skill extraction evaluation preparation

Status: **Phase 2A benchmark frozen and evaluated**. The deterministic extraction and normalization implementation was not changed.

## Existing implementation and vocabulary

The deterministic evaluation entry point is `preprocessing.skill_extraction_pipeline.extract_skills(..., enable_llm=False)`. It calls `preprocessing.regex_skill_extractor.extract_skill_details`, then normalizes and categorizes results. Rule extraction is always used; the optional Gemini path is disabled by default and was not used here. Evidence metadata records the matched surface, section, evidence type, method, and mention count. Overlapping candidates are resolved longest-first. `preprocessing.skill_normalizer.normalize_skill` performs exact, case-insensitive key lookup; it does not normalize arbitrary substrings. `normalize_skills` canonicalizes and deduplicates while retaining the highest confidence. The confidence values and extraction-method weights are heuristics, not probabilities or quality scores.

At the current `origin/main` revision, the taxonomy has **243 unique canonical target names** and `SKILL_ALIASES` has **316 surface-to-canonical entries**. Of those keys, 227 are canonical lowercase spellings and 89 are additional alias spellings; `CANONICAL_SKILLS` independently supports canonical-name lookup. This means “316 aliases” should more precisely be described as 316 mapping entries/surfaces, including canonical spellings. Ambiguity guards cover **29 alias keys**: 14 list-only, 8 case-sensitive, and 7 context-sensitive. See `preprocessing/skill_normalizer.py`, especially `SKILL_ALIASES`, `LIST_ONLY_ALIASES`, `CASE_SENSITIVE_ALIASES`, `CONTEXT_ALIASES`, and `CONTEXT_ALLOWED_FOLLOWERS`.

## Existing labeled set and reproduced result

`tests/data/skill_labels.json` contains **37 cases**: 20 synthetic, one PDF, and 16 excerpts sourced from `datasets/resumes.csv`. The documented split is by case/resume: development 11, validation 9, held-out test 17. Source counts are dev 10 synthetic + 1 PDF; validation 4 synthetic + 5 corpus; test 6 synthetic + 11 corpus. **Zero of 37 labels are marked human-reviewed.** The historical report says the corpus excerpts were sampled from 24 job categories covering 15 categories; the source mix and label file are too small to support broad real-world claims.

Reproduction command, executed against the repository's deterministic pipeline with the existing venv:

```powershell
.\.venv\Scripts\python.exe tests/evaluate_skill_extraction.py --split test --json
```

Reproduced test result: **17 cases; 75 TP, 1 FP, 0 FN; micro precision 98.7%, recall 100.0%, F1 99.3%; per-resume macro precision 94.1%, recall 100.0%, F1 94.1%**. The only current false positive is the AWS cloud label extracted from an American Welding Society/welding credential context. The current JSON report also records 75 expected test labels, 25 “acceptable” labels, and 22 unsupported-vocabulary labels across those excerpts. These are computed against draft annotations, not human ground truth.

The exact micro arithmetic is 75/(75+1) precision, 75/(75+0) recall, and harmonic-mean F1. Macro is the unweighted mean of each case's metrics. Historical documentation records an earlier v1 result of 74 TP / 3 FP / 3 FN; that is a prior extractor version and must not be mixed with the reproduced post-change result. Historical records also state two held-out synthetic labels were corrected after their text was inspected, and that the test split was printed during a prior full evaluation. Consequently, this is not a fully untouched final test set.

### Metric and evidence limitations

- The test contains only 17 excerpts and 76 counted predictions/correct labels; one error materially affects precision. It is too small for a general accuracy claim.
- Labels are drafts, not independently adjudicated. Six test cases are synthetic and 11 come from one resume corpus; the dataset PDF is outside test. These sources do not establish performance across occupations, geographies, languages, scanned documents, or current resume formats.
- Development examples were explicitly used to design rules. Validation was used to check rule changes. Held-out errors and label corrections were inspected historically, creating a leakage/selection risk even though the AWS rule was documented as not changed from that test error.
- The v2 corpus examples were selected and labeled by reading text, not by independent annotators with measured agreement. The original set includes unsupported labels and an “acceptable” allowance whose annotation consistency has not been measured.
- The evaluator treats each canonical skill as a set item per excerpt; repeated mentions do not add support. Macro metrics average by excerpt, not by skill. A resume with no gold labels and no predictions receives precision=recall=F1=1 in the old `score_case`, so empty/empty cases can raise macro scores. When there are no predicted positives or no gold positives, the old helper also uses 1.0 for the undefined metric. The `acceptable` set is removed from FP but not FN; this is asymmetric if “acceptable” means a true alternative.
- The reported macro F1 is a per-resume average, not macro-by-skill. Existing `per_category` groups errors by the skill taxonomy category, rather than the excerpt's evaluation category; categories without errors are absent. Existing evaluation reports false positives and misses per case but has no exact-set rate, confidence interval, or support threshold for per-skill scores.
- Taxonomy “coverage” is not measured for the general corpus: the 2,484-PDF corpus is not labeled. Out-of-vocabulary labels in the small labeled set show gaps but are not a population estimate.

### AWS ambiguity, not fixed in this phase

`SKILL_ALIASES` maps lowercase `aws` directly to canonical `AWS`; it is not in one of the 29 guarded ambiguity sets. `regex_skill_extractor` includes this mapping in `_UNAMBIGUOUS_PATTERNS` and matches it case-insensitively as a whole token, without checking surrounding cloud context. Therefore “AWS” in an American Welding Society credential can become AWS (cloud). The held-out error is documented as `corpus_14528265` in `docs/SKILL_EXTRACTION_EVALUATION.md`. It is retained as an explicit ambiguity case in the proposed benchmark, but neither algorithm nor taxonomy was changed.

## Proposed synthetic benchmark

Files prepared:

- Machine-readable draft: `tests/data/skill_extraction_benchmark_proposal.json`
- Blinded human-review sheet: `tests/data/skill_extraction_benchmark_review.csv`
- Guarded evaluator: `tests/evaluate_skill_extraction_benchmark.py`
- Owner-reviewed annotations: `tests/data/skill_extraction_benchmark_review_final.csv` (the original blinded worksheet remains preserved)
- Frozen evaluation outputs: `evaluation_results/phase2a/skill_extraction_benchmark.md` and `.json`

The proposal has **100 manually authored synthetic excerpts**, all with `source_type=synthetic`; it contains no real resumes or personal identifiers. It is balanced at 10 examples in each category: programming languages; frameworks/APIs; databases; cloud/DevOps; AI/ML; data/BI; security/testing/tools; aliases and multi-term forms; employment/project context; and ambiguous, negative, out-of-vocabulary, and noisy text. Difficulty tags are 26 easy, 43 medium, and 31 hard. The intended partition is 20 development candidates (two per category) and 80 held-out candidates (eight per category). There are nine explicitly tagged ambiguity examples and seven excerpts with proposed unsupported concepts (eight distinct unsupported concepts). The initial JSON and original blinded worksheet were proposals with blank review fields. The final CSV was AI-assisted, explicitly reviewed and approved by the project owner; extractor predictions were not consulted. These approved fields were imported into the frozen JSON, while proposal fields were preserved separately.

Coverage includes languages/frameworks/databases/cloud/DevOps/AI/data/security/tools, multi-word labels, aliases and case/punctuation variations, explicit and prose/project mentions, ambiguous abbreviations and ordinary-word traps, true no-skill negatives, unsupported concepts, and OCR-like corruption. The excerpts are authored examples, not a representative resume sample. They were created with knowledge of the current taxonomy and rule design; therefore the `heldout_candidate` partition is provisional and is **not a blinded or independent final test set**. Keep it frozen after review and do not tune rules against it. For a stronger final generalization claim, commission a separate blind set from an independent source/annotator after this challenge set is frozen.

The original `skill_extraction_benchmark_review.csv` remains the blinded worksheet. The completed `skill_extraction_benchmark_review_final.csv` contains the owner-approved annotations, semicolon-separated canonical lists, explicit `[]` values, and `surface=>canonical` mappings. It is retained as source evidence and is not rewritten by evaluation.

## Annotation protocol

1. Annotate a skill only when the excerpt explicitly names a capability, technology, tool, framework, language, method, or job-relevant soft skill, or clearly demonstrates it through a specific activity. Do not infer a skill from a job title, industry, employer, degree, generic claim, or future proposal.
2. Map each supported mention to exactly one current canonical name from `preprocessing/skill_normalizer.py`. Record the observed noncanonical surface-to-canonical pair separately for alias-coverage analysis. Do not count repeated appearances more than once per excerpt for extraction metrics; record repeated mention context in notes if useful.
3. Resolve abbreviations using the excerpt's local meaning, not the intended taxonomy label. A cloud-context AWS mention may mean Amazon Web Services; a welding credential or society mention is not cloud AWS. Apply the same contextual standard to Go, C/R, Spring, Oracle, Excel, Windows, Swift, Flask, Shell, ML, and similar strings. If unresolved, adjudicate before freezing rather than label opportunistically.
4. Put real skills outside the current canonical vocabulary in `human_reviewed_unsupported_mentions`, not in the supported canonical list. These do not become false negatives in extractor P/R/F1; they contribute to a separate taxonomy-coverage estimate.
5. Mark hard negatives with an empty reviewed skill list. Words that look like skills in ordinary use are negatives unless the excerpt supports the technical meaning. Corrupted/OCR-like text is labeled only when a human can confidently recover the intended skill; otherwise record ambiguity and do not guess.
6. `human_reviewed_acceptable_skills` is an optional set of defensible alternatives. The evaluator does not count them as FP, but exact-set match remains strict against the reviewed canonical set. Use sparingly; unresolved ambiguity is better adjudicated than broadly forgiven.
7. Intended protocol: independent annotation before proposal/extractor review, followed by second-reviewer adjudication for ambiguous cases. Actual Phase 2A provenance differs: annotations were AI-assisted and explicitly reviewed and approved by the project owner; extractor predictions were not consulted, but there was no independent second annotator and no agreement statistic. Interpret results with this limitation.

## New evaluation methodology and safe reproduction

The new evaluator is designed for excerpt-level set scoring after the owner approves annotations. TP = predicted ∩ reviewed; FN = reviewed − predicted; FP = predicted − reviewed − acceptable. Micro P/R/F1 aggregate skill-excerpt decisions. Macro P/R/F1 average over excerpts with at least one gold or predicted supported skill; empty/empty excerpts are excluded from macro but included in exact-set and negative false-alarm reporting. Undefined P/R/F1 is zero. Exact-set match compares predicted and reviewed skill sets strictly. Per-category groups by `evaluation_category`; per-skill details are emitted only with at least five gold excerpts. Unsupported labels are excluded from extraction error counts and reported in taxonomy coverage. Alias coverage checks reviewed surface/canonical pairs against the current normalizer mapping; it is not extraction accuracy.

Uncertainty is reported at excerpt level: Wilson 95% intervals for exact-set rate and negative false-alarm rate, plus a deterministic 2,000-resample percentile bootstrap (seed 20261212) for micro P/R/F1 and active-example macro F1. Resampling excerpts preserves within-excerpt clustering. These intervals still describe only this synthetic sample; they do not fix sample-selection bias. The script reports point metrics and errors by example/category/skill. No confidence interval is provided for per-category/per-skill slices due small support.

The evaluator is deliberately gated. It requires `--confirm-frozen`, `state: frozen`, all human-reviewed lists populated (an empty list is valid), every row marked `reviewed`, and a matching sibling SHA-256 file. The final dataset passes this gate. Any future annotation change requires a new reviewed freeze and matching checksum before reevaluation. Reproduce the current frozen result with:

```powershell
.\.venv\Scripts\python.exe tests/evaluate_skill_extraction_benchmark.py --confirm-frozen --json
.\.venv\Scripts\python.exe tests/evaluate_skill_extraction_benchmark.py --confirm-frozen --markdown
```

The existing baseline can be reproduced separately without opening the proposed set:

```powershell
.\.venv\Scripts\python.exe tests/evaluate_skill_extraction.py --split test --json
```

The baseline note above describes the earlier preparation stage. Final benchmark results, exact reproduction commands, provenance, full partition/category/difficulty metrics, confidence intervals, and complete error inventory are recorded in `evaluation_results/phase2a/skill_extraction_benchmark.md`; machine-readable per-case results are in the adjacent JSON. The benchmark ran locally on Windows 11 with CPython 3.12.10, against the deterministic extractor with LLM disabled. It made no network/provider calls. No extraction rules, application code, application dependencies, or taxonomy were changed.


## Frozen benchmark result summary

- Reviewed CSV SHA-256: `cd050dffb85c4d4c24b22b5bc8425dd51c1f50a8b10faf853f9fb27300d5a4cc`.
- Frozen JSON SHA-256: see `tests/data/skill_extraction_benchmark_proposal.json.sha256` (the digest covers the final JSON, not the CSV).
- Composition: 100 reviewed synthetic excerpts; 20 development candidates and 80 held-out candidates; 10 balanced categories; difficulty tags: 26 easy, 43 medium, 31 hard. Reviewed labels contain 201 supported skill instances across 133 distinct canonical names, 34 alias/surface mappings, 16 unsupported concept instances, 0 acceptable-alternative labels, 17 negatives and 83 positives. Current taxonomy has 243 canonical targets.
- Overall deterministic extraction: 189 TP, 7 FP, 12 FN; micro precision 96.43%, recall 94.03%, F1 95.21%; macro F1 89.83%; strict exact-set accuracy 83/100 (83%).
- Development candidate: 42 TP, 1 FP, 1 FN; micro F1 97.67%; exact set 18/20 (90%). Held-out candidate: 147 TP, 6 FP, 11 FN; micro F1 94.53%; exact set 65/80 (81.25%). These partitions are not a conventional blind train/test design: the held-out examples were authored with knowledge of the current rules/taxonomy and are not an independent external test.
- Negative false alarms: 6/17 (35.29%) overall; ambiguity-tagged negatives: 1/9 (11.11%). Normalizer-only alias mapping coverage: 26/34 (76.47%); this does not establish extractor alias attribution.
- Results are an engineering challenge-set measurement only. There was AI-assisted annotation with owner review, no independent second annotator, and no inter-annotator agreement estimate. Intervals and complete error notes are documented in the detailed report. No public README performance claim was added.

## Future improvement backlog — not implemented

The extractor baseline is accepted as measured; this backlog does not authorize or describe algorithm changes in this evaluation phase. Because the held-out candidate labels, examples, predictions, and errors have now been inspected and published, this partition is **spent** and must not be presented as a fresh blind evaluation after future tuning. Any tuning informed by these examples must be evaluated on a separately authored, independently reviewed blind set.

1. **Contextual false positives:** investigate AWS in American Welding Society context, product/company names such as Snowflake in unrelated prose, proposed future use, and technologies mentioned without evidence of use. Preserve the current extraction rules until a separate approved optimization task.
2. **Ambiguous names and ordinary-word collisions:** assess short or overloaded forms such as `ML`/`ml`, AWS, Go, C, R, and framework/product names using context and capitalization. Any proposed rule must be measured on fresh examples not used to design it.
3. **Single-character and short language names:** improve evidence handling for C and R without introducing broad substring matches or suppressing valid technical mentions.
4. **Punctuation, spacing, and versions:** evaluate forms such as `C / C++`, `CI / CD`, `CI-CD`, `C++17`, and `Next JS`; record normalization separately from extraction so a canonical mapping is not mistaken for a surface match.

The Phase 2A benchmark and its accepted results remain frozen as a reproducible historical baseline. The full score breakdown and error inventory are in `evaluation_results/phase2a/skill_extraction_benchmark.md`.
