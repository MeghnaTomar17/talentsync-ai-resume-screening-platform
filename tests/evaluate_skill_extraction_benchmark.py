"""Score the Phase 2A human-reviewed benchmark after it is frozen.

This evaluator intentionally refuses the draft proposal. A reviewer must copy
adjudicated labels into the machine-readable JSON, mark every case reviewed,
freeze the file, and write a sibling SHA-256 file before evaluation is enabled.
The script uses the deterministic regex pipeline only; it never calls Gemini.

After review/freeze, run from the repository root:
    python tests/evaluate_skill_extraction_benchmark.py --confirm-frozen --json
    python tests/evaluate_skill_extraction_benchmark.py --confirm-frozen --markdown
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATASET = ROOT / "tests/data/skill_extraction_benchmark_proposal.json"
sys.path.insert(0, str(ROOT))


def wilson(successes: int, trials: int, z: float = 1.959963984540054) -> list[float] | None:
    """Two-sided 95% Wilson score interval for a binomial proportion."""
    if trials == 0:
        return None
    p = successes / trials
    denom = 1 + z * z / trials
    center = (p + z * z / (2 * trials)) / denom
    half = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denom
    return [round(max(0.0, center - half), 6), round(min(1.0, center + half), 6)]


def _prf(tp: int, fp: int, fn: int) -> dict[str, float]:
    # Explicit zero-division rule: an undefined precision, recall or F1 is 0.
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def _counts(rows: list[dict[str, Any]]) -> dict[str, Any]:
    tp = sum(len(r["tp"]) for r in rows)
    fp = sum(len(r["fp"]) for r in rows)
    fn = sum(len(r["fn"]) for r in rows)
    metrics = _prf(tp, fp, fn)
    macro_rows = [r for r in rows if r["gold"] or r["predicted"]]
    exact = sum(r["exact_match"] for r in rows)
    negative = [r for r in rows if not r["gold"]]
    negative_false_alarms = sum(bool(r["predicted"]) for r in negative)
    return {
        "examples": len(rows), "eligible_examples_for_macro": len(macro_rows),
        "tp": tp, "fp": fp, "fn": fn, **metrics,
        "macro_precision": sum(r["metrics"]["precision"] for r in macro_rows) / len(macro_rows) if macro_rows else 0.0,
        "macro_recall": sum(r["metrics"]["recall"] for r in macro_rows) / len(macro_rows) if macro_rows else 0.0,
        "macro_f1": sum(r["metrics"]["f1"] for r in macro_rows) / len(macro_rows) if macro_rows else 0.0,
        "exact_skill_set_matches": exact,
        "exact_skill_set_rate": exact / len(rows) if rows else 0.0,
        "exact_skill_set_wilson_95": wilson(exact, len(rows)),
        "negative_examples": len(negative),
        "negative_false_alarm_examples": negative_false_alarms,
        "negative_false_alarm_rate": negative_false_alarms / len(negative) if negative else 0.0,
        "negative_false_alarm_wilson_95": wilson(negative_false_alarms, len(negative)),
    }


def _bootstrap_intervals(rows: list[dict[str, Any]], seed: int = 20261212, repetitions: int = 2000) -> dict[str, list[float]] | None:
    """Percentile bootstrap over excerpts, preserving within-excerpt clustering."""
    if not rows:
        return None
    rng = random.Random(seed)
    samples: dict[str, list[float]] = defaultdict(list)
    for _ in range(repetitions):
        sample = [rng.choice(rows) for _ in rows]
        summary = _counts(sample)
        for name in ("precision", "recall", "f1", "macro_f1"):
            samples[name].append(summary[name])
    intervals = {}
    for name, values in samples.items():
        values.sort()
        intervals[name] = [round(values[int(0.025 * (repetitions - 1))], 6),
                           round(values[int(0.975 * (repetitions - 1))], 6)]
    return intervals


def _guarded_cases(dataset_path: Path, confirm_frozen: bool) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if not confirm_frozen:
        raise ValueError("Refusing to evaluate without --confirm-frozen; human review and a frozen dataset are required.")
    data = json.loads(dataset_path.read_text(encoding="utf-8"))
    if data.get("state") != "frozen" or data.get("do_not_evaluate_before_review_and_freeze") is not False:
        raise ValueError("Dataset is still a draft. Do not score the proposed benchmark.")
    digest_path = dataset_path.with_suffix(dataset_path.suffix + ".sha256")
    if not digest_path.is_file():
        raise ValueError(f"Frozen-dataset checksum is missing: {digest_path}")
    expected_digest = digest_path.read_text(encoding="ascii").split()[0]
    actual_digest = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    if expected_digest != actual_digest:
        raise ValueError("Frozen dataset SHA-256 does not match its sidecar; review/freeze state changed.")
    cases = data.get("cases", [])
    required_lists = ("human_reviewed_skills", "human_reviewed_acceptable_skills",
                      "human_reviewed_unsupported_mentions", "human_reviewed_alias_mappings")
    ids = set()
    for case in cases:
        if case.get("review_status") != "reviewed":
            raise ValueError(f"Case {case.get('example_id')} is not marked reviewed.")
        if case.get("example_id") in ids:
            raise ValueError(f"Duplicate example_id: {case.get('example_id')}")
        ids.add(case.get("example_id"))
        if any(not isinstance(case.get(key), list) for key in required_lists):
            raise ValueError(f"Case {case.get('example_id')} is missing a reviewed list annotation.")
    return data, cases


def evaluate(dataset_path: Path, confirm_frozen: bool) -> dict[str, Any]:
    data, cases = _guarded_cases(dataset_path, confirm_frozen)
    from preprocessing.skill_extraction_pipeline import extract_skills
    from preprocessing.skill_normalizer import CANONICAL_SKILLS, normalize_skill

    canonical_names = set(CANONICAL_SKILLS.values())
    results = []
    taxonomy_supported = 0
    taxonomy_unsupported = 0
    alias_pairs = []
    for case in cases:
        gold = set(case["human_reviewed_skills"])
        acceptable = set(case["human_reviewed_acceptable_skills"])
        unsupported = set(case["human_reviewed_unsupported_mentions"])
        if gold & acceptable:
            raise ValueError(f"Case {case['example_id']} repeats a gold label in acceptable skills.")
        if gold - canonical_names:
            raise ValueError(f"Case {case['example_id']} has non-canonical reviewed labels: {sorted(gold - canonical_names)}")
        if acceptable - canonical_names:
            raise ValueError(f"Case {case['example_id']} has non-canonical acceptable labels: {sorted(acceptable - canonical_names)}")
        if unsupported & canonical_names:
            raise ValueError(f"Case {case['example_id']} marks a supported canonical name as unsupported.")
        output = extract_skills(case["resume_excerpt"], enable_llm=False)
        predicted = set(output["extracted_skills"])
        tp = predicted & gold
        fp = predicted - gold - acceptable
        fn = gold - predicted
        m = _prf(len(tp), len(fp), len(fn))
        results.append({
            "example_id": case["example_id"], "partition": case.get("proposed_partition"),
            "category": case["evaluation_category"], "difficulty": case["difficulty"],
            "resume_excerpt": case["resume_excerpt"],
            "unsupported_mentions": sorted(unsupported),
            "ambiguity_case": bool(case.get("ambiguity_case")),
            "gold": sorted(gold), "predicted": sorted(predicted), "tp": sorted(tp),
            "fp": sorted(fp), "fn": sorted(fn), "metrics": m,
            "exact_match": predicted == gold,
        })
        taxonomy_supported += len(gold)
        taxonomy_unsupported += len(unsupported)
        for mapping in case["human_reviewed_alias_mappings"]:
            raw, expected = mapping["surface"], mapping["canonical"]
            if expected not in gold | acceptable:
                raise ValueError(f"Case {case['example_id']} maps alias {raw!r} to a label absent from its reviewed skill set.")
            actual, _ = normalize_skill(raw)
            alias_pairs.append({"example_id":case["example_id"],"surface":raw,"expected":expected,
                                "normalized":actual,"covered":actual == expected})

    by_partition = defaultdict(list)
    by_category = defaultdict(list)
    by_difficulty = defaultdict(list)
    for r in results:
        by_partition[r["partition"]].append(r)
        by_category[r["category"]].append(r)
        by_difficulty[r["difficulty"]].append(r)
    per_skill = defaultdict(lambda: {"gold_support":0,"tp":0,"fp":0,"fn":0})
    for r in results:
        for s in r["gold"]: per_skill[s]["gold_support"] += 1
        for s in r["tp"]: per_skill[s]["tp"] += 1
        for s in r["fp"]: per_skill[s]["fp"] += 1
        for s in r["fn"]: per_skill[s]["fn"] += 1
    per_skill_supported = {}
    for skill, counts in sorted(per_skill.items()):
        if counts["gold_support"] >= 5:
            per_skill_supported[skill] = {**counts, **_prf(counts["tp"],counts["fp"],counts["fn"])}
    ambiguity_rows = [r for r in results if r["ambiguity_case"]]
    coverage_total = taxonomy_supported + taxonomy_unsupported
    return {
        "dataset_state": data["state"], "examples": len(cases), "source_types": sorted({c["source_type"] for c in cases}),
        "overall": _counts(results), "bootstrap_95_excerpt_level": _bootstrap_intervals(results),
        "by_partition": {k:_counts(v) for k,v in sorted(by_partition.items())},
        "by_evaluation_category": {k:_counts(v) for k,v in sorted(by_category.items())},
        "by_difficulty": {k:_counts(v) for k,v in sorted(by_difficulty.items())},
        "ambiguity_specific": _counts(ambiguity_rows),
        "per_skill_min_gold_support_5": per_skill_supported,
        "taxonomy_coverage_unique_labels_per_excerpt": {
            "supported_label_instances":taxonomy_supported,"unsupported_label_instances":taxonomy_unsupported,
            "coverage":taxonomy_supported/coverage_total if coverage_total else None,
            "note":"Counts reviewed unique canonical labels and reviewed unsupported concepts per excerpt; repeated textual occurrences are deduplicated."},
        "alias_mapping_coverage": {
            "reviewed_alias_pairs":len(alias_pairs),"mapped_to_expected_canonical":sum(x["covered"] for x in alias_pairs),
            "coverage":sum(x["covered"] for x in alias_pairs)/len(alias_pairs) if alias_pairs else None,
            "pairs":alias_pairs},
        "false_positive_examples":[r for r in results if r["fp"]],
        "false_negative_examples":[r for r in results if r["fn"]],
        "zero_division":"0 for undefined precision/recall/F1; empty/empty examples count for exact set match and negative-example false-alarm rate, but are excluded from per-example macro P/R/F1.",
        "uncertainty":"Wilson 95% intervals for excerpt-level exact match and negative false-alarm rate; percentile bootstrap for macro F1 resamples excerpts (seed 20261212, 2000 replicates). Micro P/R/F1 are point estimates; skill decisions within an excerpt are correlated.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--confirm-frozen", action="store_true")
    parser.add_argument("--json", action="store_true", help="print complete machine-readable report")
    parser.add_argument("--markdown", action="store_true", help="print a compact summary table")
    args = parser.parse_args()
    try:
        report = evaluate(args.dataset, args.confirm_frozen)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"Evaluation blocked: {exc}", file=sys.stderr)
        return 2
    if args.markdown:
        m=report["overall"]
        print("| Cases | TP | FP | FN | Micro P | Micro R | Micro F1 | Macro F1 | Exact-set rate |")
        print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        print(f"| {m['examples']} | {m['tp']} | {m['fp']} | {m['fn']} | {m['precision']:.4f} | {m['recall']:.4f} | {m['f1']:.4f} | {m['macro_f1']:.4f} | {m['exact_skill_set_rate']:.4f} |")
    else:
        print(json.dumps(report, indent=2 if args.json else None, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
