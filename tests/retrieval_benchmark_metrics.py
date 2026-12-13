"""Metric helpers for the Phase 2B retrieval benchmark.

No application modules or models are imported here. Unjudged documents receive
grade 0 in conservative ranking metrics, and duplicate groups can be collapsed
so repeated descriptions cannot earn multiple relevance credits.
"""

from __future__ import annotations

import math
import random
from statistics import mean
from typing import Mapping, Sequence


def _group(doc_id: str, duplicate_groups: Mapping[str, str] | None) -> str:
    return duplicate_groups.get(doc_id, doc_id) if duplicate_groups else doc_id


def unique_ranked_groups(
    ranking: Sequence[str], duplicate_groups: Mapping[str, str] | None = None
) -> list[str]:
    """Retain each document/description group once, at its first rank."""
    seen: set[str] = set()
    result: list[str] = []
    for doc_id in ranking:
        group_id = _group(doc_id, duplicate_groups)
        if group_id not in seen:
            seen.add(group_id)
            result.append(group_id)
    return result


def _group_grades(
    grades: Mapping[str, int], duplicate_groups: Mapping[str, str] | None
) -> dict[str, int]:
    grouped: dict[str, int] = {}
    for doc_id, grade in grades.items():
        group_id = _group(doc_id, duplicate_groups)
        grouped[group_id] = max(grouped.get(group_id, 0), int(grade))
    return grouped


def precision_at_k(
    ranking: Sequence[str], grades: Mapping[str, int], k: int,
    *, threshold: int = 2, duplicate_groups: Mapping[str, str] | None = None,
) -> float:
    if k <= 0:
        raise ValueError("k must be positive")
    order = unique_ranked_groups(ranking, duplicate_groups)[:k]
    judged = _group_grades(grades, duplicate_groups)
    return sum(judged.get(doc_id, 0) >= threshold for doc_id in order) / k


def judged_coverage_at_k(
    ranking: Sequence[str], grades: Mapping[str, int], k: int,
    *, duplicate_groups: Mapping[str, str] | None = None,
) -> float:
    if k <= 0:
        raise ValueError("k must be positive")
    order = unique_ranked_groups(ranking, duplicate_groups)[:k]
    judged = _group_grades(grades, duplicate_groups)
    return sum(doc_id in judged for doc_id in order) / k


def judged_recall_at_k(
    ranking: Sequence[str], grades: Mapping[str, int], k: int,
    *, threshold: int = 2, duplicate_groups: Mapping[str, str] | None = None,
) -> float | None:
    if k <= 0:
        raise ValueError("k must be positive")
    judged = _group_grades(grades, duplicate_groups)
    relevant = {doc_id for doc_id, grade in judged.items() if grade >= threshold}
    if not relevant:
        return None
    retrieved = set(unique_ranked_groups(ranking, duplicate_groups)[:k])
    return len(relevant & retrieved) / len(relevant)


def mrr_at_k(
    ranking: Sequence[str], grades: Mapping[str, int], k: int,
    *, threshold: int = 2, duplicate_groups: Mapping[str, str] | None = None,
) -> float | None:
    if k <= 0:
        raise ValueError("k must be positive")
    judged = _group_grades(grades, duplicate_groups)
    if not any(grade >= threshold for grade in judged.values()):
        return None
    for rank, doc_id in enumerate(unique_ranked_groups(ranking, duplicate_groups)[:k], start=1):
        if judged.get(doc_id, 0) >= threshold:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(
    ranking: Sequence[str], grades: Mapping[str, int], k: int,
    *, duplicate_groups: Mapping[str, str] | None = None,
) -> float | None:
    if k <= 0:
        raise ValueError("k must be positive")
    judged = _group_grades(grades, duplicate_groups)

    def dcg(values: Sequence[int]) -> float:
        return sum((2**grade - 1) / math.log2(rank + 1) for rank, grade in enumerate(values, start=1))

    actual = [judged.get(doc_id, 0) for doc_id in unique_ranked_groups(ranking, duplicate_groups)[:k]]
    ideal = sorted(judged.values(), reverse=True)[:k]
    ideal_dcg = dcg(ideal)
    if ideal_dcg == 0:
        return None
    return dcg(actual) / ideal_dcg


def hit_rate_at_k(
    ranking: Sequence[str], grades: Mapping[str, int], k: int,
    *, threshold: int = 2, duplicate_groups: Mapping[str, str] | None = None,
) -> float:
    if k <= 0:
        raise ValueError("k must be positive")
    judged = _group_grades(grades, duplicate_groups)
    return float(any(judged.get(doc_id, 0) >= threshold for doc_id in unique_ranked_groups(ranking, duplicate_groups)[:k]))


def average_precision_full(
    ranking: Sequence[str], grades: Mapping[str, int], *, threshold: int = 2,
    fully_judged: bool = False, duplicate_groups: Mapping[str, str] | None = None,
) -> float | None:
    """MAP for a fully judged ranking; refuse incomplete pools."""
    if not fully_judged:
        raise ValueError("MAP is only defined here for an explicitly fully judged ranking")
    order = unique_ranked_groups(ranking, duplicate_groups)
    judged = _group_grades(grades, duplicate_groups)
    if set(order) != set(judged):
        raise ValueError("fully judged ranking and judgment IDs must match exactly")
    relevant_total = sum(grade >= threshold for grade in judged.values())
    if relevant_total == 0:
        return None
    hits = 0
    precisions = []
    for rank, doc_id in enumerate(order, start=1):
        if judged[doc_id] >= threshold:
            hits += 1
            precisions.append(hits / rank)
    return sum(precisions) / relevant_total


def stable_rank(scores: Mapping[str, float], ordinals: Mapping[str, int]) -> list[str]:
    """Sort score descending, then by stable corpus/candidate ordinal."""
    return sorted(scores, key=lambda doc_id: (-float(scores[doc_id]), int(ordinals[doc_id])))


def paired_bootstrap_ci(
    system_a: Mapping[str, float | None], system_b: Mapping[str, float | None], *,
    resamples: int = 2000, seed: int = 20261212,
    strata: Mapping[str, str] | None = None, confidence: float = 0.95,
) -> dict[str, float | int]:
    """Percentile CI for paired A-B query differences, optionally stratified."""
    if resamples <= 0 or not 0 < confidence < 1:
        raise ValueError("resamples must be positive and confidence must be in (0, 1)")
    paired = {
        qid: float(system_a[qid]) - float(system_b[qid])
        for qid in system_a.keys() & system_b.keys()
        if system_a[qid] is not None and system_b[qid] is not None
    }
    if not paired:
        raise ValueError("no queries have defined paired scores")

    groups: dict[str, list[str]] = {}
    for qid in paired:
        key = strata.get(qid, "__all__") if strata else "__all__"
        groups.setdefault(key, []).append(qid)

    rng = random.Random(seed)
    samples: list[float] = []
    for _ in range(resamples):
        chosen = [rng.choice(ids) for ids in groups.values() for _ in ids]
        samples.append(mean(paired[qid] for qid in chosen))
    samples.sort()
    alpha = (1.0 - confidence) / 2.0
    lo = samples[max(0, math.floor(alpha * resamples))]
    hi = samples[min(resamples - 1, math.ceil((1.0 - alpha) * resamples) - 1)]
    return {
        "paired_queries": len(paired),
        "mean_difference": mean(paired.values()),
        "ci_low": lo,
        "ci_high": hi,
        "confidence": confidence,
        "resamples": resamples,
        "seed": seed,
    }


def unstratified_paired_bootstrap_ci(
    system_a: Mapping[str, float | None], system_b: Mapping[str, float | None], *,
    resamples: int = 2000, seed: int = 20261212, confidence: float = 0.95,
) -> dict[str, float | int]:
    """Deterministic exploratory CI over paired queries, sorted by query ID.

    Kept separate from the preregistered helper so its historical stratified
    outputs and procedure remain unchanged.
    """
    if resamples <= 0 or not 0 < confidence < 1:
        raise ValueError("resamples must be positive and confidence must be in (0, 1)")
    query_ids = sorted(
        qid for qid in system_a.keys() & system_b.keys()
        if system_a[qid] is not None and system_b[qid] is not None
    )
    if not query_ids:
        raise ValueError("no queries have defined paired scores")
    differences = [float(system_a[qid]) - float(system_b[qid]) for qid in query_ids]
    rng = random.Random(seed)
    samples = [mean(rng.choice(differences) for _ in differences) for _ in range(resamples)]
    samples.sort()
    alpha = (1.0 - confidence) / 2.0
    lo = samples[max(0, math.floor(alpha * resamples))]
    hi = samples[min(resamples - 1, math.ceil((1.0 - alpha) * resamples) - 1)]
    return {
        "paired_queries": len(query_ids),
        "mean_difference": mean(differences),
        "ci_low": lo,
        "ci_high": hi,
        "confidence": confidence,
        "resamples": resamples,
        "seed": seed,
    }
