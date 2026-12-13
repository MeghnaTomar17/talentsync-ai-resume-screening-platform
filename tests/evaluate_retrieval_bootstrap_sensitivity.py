"""Exploratory unstratified bootstrap sensitivity for frozen Phase 2B scores.

This reads only the saved per-query metrics. It does not load the model, access
the database/provider, regenerate rankings, or alter preregistered metrics.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DEFAULT_INPUT = ROOT / "evaluation_results/phase2b/retrieval_metrics.json"
DEFAULT_OUTPUT = ROOT / "evaluation_results/phase2b/exploratory_bootstrap_sensitivity.json"

COMPARISONS = (
    ("A_production_tfidf", "B_production_faiss"),
    ("A_production_tfidf", "C_shared_clean_input_tfidf"),
    ("B_production_faiss", "C_shared_clean_input_tfidf"),
)
METRICS = ("P@5", "NDCG@5")


def build_sensitivity_report(scored: dict[str, Any]) -> dict[str, Any]:
    """Resample paired query differences without target-role stratification."""
    from tests.retrieval_benchmark_metrics import unstratified_paired_bootstrap_ci

    if scored.get("status") != "scored_from_frozen_owner_approved_judgments":
        raise ValueError("input does not contain scored frozen judgments")
    per_query = scored["recommendation"]["per_query"]
    comparisons: dict[str, dict[str, Any]] = {}
    for left, right in COMPARISONS:
        comparison_key = f"{left}_minus_{right}"
        comparisons[comparison_key] = {}
        for metric in METRICS:
            left_scores = {qid: vals[left][metric] for qid, vals in per_query.items()}
            right_scores = {qid: vals[right][metric] for qid, vals in per_query.items()}
            comparisons[comparison_key][metric] = unstratified_paired_bootstrap_ci(
                left_scores,
                right_scores,
                resamples=2000,
                seed=20261212,
                confidence=0.95,
            )
    return {
        "analysis": "exploratory_unstratified_paired_bootstrap_sensitivity",
        "source_metrics_file": "evaluation_results/phase2b/retrieval_metrics.json",
        "source_query_count": len(per_query),
        "resampling_unit": "paired recommendation query profiles sampled with replacement",
        "stratified": False,
        "query_id_order": "lexicographically sorted before seeded sampling for reproducibility",
        "resamples": 2000,
        "seed": 20261212,
        "confidence": 0.95,
        "difference_direction": "system_a_minus_system_b",
        "metrics": list(METRICS),
        "comparisons": comparisons,
        "limitations": [
            "Exploratory sensitivity analysis; it does not replace the preregistered role-stratified results.",
            "Only 15 synthetic profiles and pooled owner-reviewed judgments are represented.",
            "Intervals do not establish real-world statistical significance or generalization.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build_sensitivity_report(json.loads(args.input.read_text(encoding="utf-8")))
    report["source_metrics_sha256"] = hashlib.sha256(args.input.read_bytes()).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
