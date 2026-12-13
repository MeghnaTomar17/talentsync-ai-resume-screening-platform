import math

import pytest

from tests import evaluate_retrieval_benchmark as benchmark
from tests.evaluate_retrieval_bootstrap_sensitivity import build_sensitivity_report
from tests.verify_retrieval_frozen_metrics import verify_frozen_metrics
from tests.retrieval_benchmark_metrics import (
    average_precision_full,
    hit_rate_at_k,
    judged_coverage_at_k,
    judged_recall_at_k,
    mrr_at_k,
    ndcg_at_k,
    paired_bootstrap_ci,
    precision_at_k,
    stable_rank,
)


def test_precision_coverage_and_hit_rate_use_fixed_k_denominator():
    ranking = ["a", "b"]
    grades = {"a": 3}
    assert precision_at_k(ranking, grades, 3) == pytest.approx(1 / 3)
    assert judged_coverage_at_k(ranking, grades, 3) == pytest.approx(1 / 3)
    assert hit_rate_at_k(ranking, grades, 3) == 1.0


def test_judged_recall_and_mrr_use_grade_two_threshold():
    ranking = ["weak", "relevant", "other"]
    grades = {"weak": 1, "relevant": 2, "other": 0, "missed": 3}
    assert judged_recall_at_k(ranking, grades, 3) == pytest.approx(0.5)
    assert mrr_at_k(ranking, grades, 3) == pytest.approx(0.5)


def test_ndcg_uses_graded_gain_and_log_discount():
    ranking = ["high", "weak", "relevant"]
    grades = {"high": 3, "weak": 1, "relevant": 2}
    dcg = 7 + 1 / math.log2(3) + 3 / 2
    ideal = 7 + 3 / math.log2(3) + 1 / 2
    assert ndcg_at_k(ranking, grades, 3) == pytest.approx(dcg / ideal)


def test_grade_one_is_weak_relevance_for_graded_ndcg_but_below_binary_threshold():
    ranking = ["a", "b"]
    grades = {"a": 1, "b": 0}
    assert precision_at_k(ranking, grades, 2) == 0
    assert hit_rate_at_k(ranking, grades, 5) == 0
    assert judged_recall_at_k(ranking, grades, 5) is None
    assert mrr_at_k(ranking, grades, 5) is None
    assert ndcg_at_k(ranking, grades, 5) == pytest.approx(1.0)


def test_empty_ground_truth_and_empty_predictions_have_explicit_results():
    assert precision_at_k([], {}, 5) == 0
    assert judged_coverage_at_k([], {}, 5) == 0
    assert hit_rate_at_k([], {}, 5) == 0
    assert judged_recall_at_k([], {}, 5) is None
    assert mrr_at_k([], {}, 5) is None
    assert ndcg_at_k([], {}, 5) is None


def test_duplicate_predictions_do_not_receive_duplicate_credit():
    assert precision_at_k(["a", "a", "b"], {"a": 3, "b": 0}, 3) == pytest.approx(1 / 3)
    assert judged_recall_at_k(["a", "a", "b"], {"a": 3, "b": 0}, 3) == 1.0


def test_duplicate_description_groups_receive_only_one_relevance_credit():
    ranking = ["a-copy-1", "a-copy-2", "b"]
    grades = {"a-copy-1": 3, "a-copy-2": 3, "b": 0}
    groups = {"a-copy-1": "same-description", "a-copy-2": "same-description", "b": "b"}
    assert precision_at_k(ranking, grades, 2, duplicate_groups=groups) == pytest.approx(0.5)
    assert judged_recall_at_k(ranking, grades, 2, duplicate_groups=groups) == pytest.approx(1.0)


def test_map_requires_and_checks_a_fully_judged_ranking():
    grades = {"a": 2, "b": 0, "c": 3}
    with pytest.raises(ValueError, match="fully judged"):
        average_precision_full(["a", "b"], grades)
    assert average_precision_full(["a", "b", "c"], grades, fully_judged=True) == pytest.approx(5 / 6)
    with pytest.raises(ValueError, match="IDs must match"):
        average_precision_full(["a", "b"], {"a": 2, "other": 0}, fully_judged=True)


def test_stable_rank_uses_ordinal_for_exact_score_ties():
    assert stable_rank({"b": 1.0, "a": 1.0, "c": 0.5}, {"b": 1, "a": 0, "c": 2}) == ["a", "b", "c"]


def test_paired_bootstrap_is_seeded_and_reports_a_minus_b():
    a = {"q1": 0.9, "q2": 0.7, "q3": None}
    b = {"q1": 0.5, "q2": 0.7, "q3": 0.1}
    one = paired_bootstrap_ci(a, b, resamples=300, seed=17, strata={"q1": "r1", "q2": "r2"})
    two = paired_bootstrap_ci(a, b, resamples=300, seed=17, strata={"q1": "r1", "q2": "r2"})
    assert one == two
    assert one["paired_queries"] == 2
    assert one["mean_difference"] == pytest.approx(0.2)
    assert one["ci_low"] == pytest.approx(0.2)
    assert one["ci_high"] == pytest.approx(0.2)


def test_exploratory_unstratified_bootstrap_uses_frozen_paired_queries():
    a_values = {"q1": (0.8, 0.8), "q2": (0.4, 0.4), "q3": (0.2, 0.2), "q4": (0.6, 0.6)}
    b_values = {"q1": (0.5, 0.5), "q2": (0.5, 0.5), "q3": (0.3, 0.3), "q4": (0.5, 0.5)}
    scored = {
        "status": "scored_from_frozen_owner_approved_judgments",
        "recommendation": {
            "per_query": {
                qid: {
                    system: {"P@5": scores[0], "NDCG@5": scores[1]}
                    for system, scores in (
                        ("A_production_tfidf", a_values[qid]),
                        ("B_production_faiss", b_values[qid]),
                        ("C_shared_clean_input_tfidf", b_values[qid]),
                    )
                }
                for qid in a_values
            }
        },
    }
    report = build_sensitivity_report(scored)
    assert report == build_sensitivity_report(scored)
    assert report["stratified"] is False
    assert report["source_query_count"] == 4
    assert report["resamples"] == 2000
    assert report["seed"] == 20261212
    result = report["comparisons"]["A_production_tfidf_minus_B_production_faiss"]["P@5"]
    assert result["mean_difference"] == pytest.approx(0.05)
    assert result["ci_low"] == pytest.approx(-0.1)
    assert result["ci_high"] == pytest.approx(0.2)
    with pytest.raises(ValueError, match="scored frozen judgments"):
        build_sensitivity_report({"status": "not_scored"})


def test_synthetic_benchmark_inputs_match_frozen_manifest_and_partitions():
    manifest = benchmark.load_json(benchmark.MANIFEST)
    frozen = manifest["synthetic_benchmark_inputs"]
    for filename, field in (("query_profiles.json", "query_profiles_sha256"),
                            ("recruiter_jobs.json", "recruiter_jobs_sha256"),
                            ("recruiter_candidates.json", "recruiter_candidates_sha256")):
        assert benchmark.sha256_file(benchmark.DATA / filename) == frozen[field]

    profiles, _ = benchmark.load_profiles()
    query_ids = [profile["query_id"] for profile in profiles["profiles"]]
    assert len(query_ids) == frozen["recommendation_profiles"] == len(set(query_ids))
    candidates = benchmark.load_json(benchmark.DATA / "recruiter_candidates.json")["candidates"]
    recruiter_jobs = benchmark.load_json(benchmark.DATA / "recruiter_jobs.json")["jobs"]
    assert len(candidates) == frozen["recruiter_candidates"]
    assert len(recruiter_jobs) == frozen["recruiter_jobs"]
    assert {c["query_profile_id"] for c in candidates} <= set(query_ids)
    assert len(candidates) * len(recruiter_jobs) == frozen["recruiter_pairwise_judgments"]


def test_frozen_metrics_recompute_without_model_and_match_saved_json():
    result = verify_frozen_metrics()
    assert result["status"] == "verified"
    assert result["recommendation_queries"] == 15
    assert result["recruiter_jobs"] == 5
    assert result["reviewed_judgments"] == 248
    assert result["models_loaded"] is False
    assert result["database_accessed"] is False
    assert result["provider_called"] is False
    assert result["repository_metrics_file_modified"] is False
    assert result["historical_bootstrap_interval_bounds_compared"] is False


def test_frozen_review_loader_checks_checksum_and_review_state(tmp_path, monkeypatch):
    review = tmp_path / "review.csv"
    review.write_text("query_id,relevance_grade,review_status\nQ1,2,approved\n", encoding="utf-8")
    digest = benchmark.sha256_file(review)
    (tmp_path / "review.csv.sha256").write_text(f"{digest}  review.csv\n", encoding="utf-8")
    monkeypatch.setattr(benchmark, "DATA", tmp_path)
    assert benchmark._load_frozen_reviews("review.csv", 1)[0]["relevance_grade"] == "2"

    review.write_text("query_id,relevance_grade,review_status\nQ1,2,pending\n", encoding="utf-8")
    digest = benchmark.sha256_file(review)
    (tmp_path / "review.csv.sha256").write_text(f"{digest}  review.csv\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="review_status=approved"):
        benchmark._load_frozen_reviews("review.csv", 1)


def test_frozen_review_loader_requires_expected_pair_count(tmp_path, monkeypatch):
    review = tmp_path / "review.csv"
    review.write_text("query_id,relevance_grade,review_status\nQ1,2,approved\n", encoding="utf-8")
    digest = benchmark.sha256_file(review)
    (tmp_path / "review.csv.sha256").write_text(f"{digest}  review.csv\n", encoding="utf-8")
    monkeypatch.setattr(benchmark, "DATA", tmp_path)
    with pytest.raises(RuntimeError, match="Expected 50 reviewed rows"):
        benchmark._load_frozen_reviews("review.csv", 50)


def test_frozen_review_loader_rejects_missing_csv_or_checksum_sidecar(tmp_path, monkeypatch):
    monkeypatch.setattr(benchmark, "DATA", tmp_path)
    with pytest.raises(RuntimeError, match="Missing reviewed judgment CSV or SHA-256 sidecar"):
        benchmark._load_frozen_reviews("review.csv", None)

    review = tmp_path / "review.csv"
    review.write_text("query_id,relevance_grade,review_status\nQ1,2,approved\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Missing reviewed judgment CSV or SHA-256 sidecar"):
        benchmark._load_frozen_reviews("review.csv", None)


def test_review_partition_validator_accepts_exact_pair_set():
    rows = [{"query_id": "Q1", "job_id": "J1"}, {"query_id": "Q2", "job_id": "J2"}]
    benchmark._validate_review_pairs(rows, ("query_id", "job_id"), {("Q1", "J1"), ("Q2", "J2")}, "test")


def test_review_partition_validator_rejects_duplicate_missing_and_unplanned_pairs():
    expected = {("Q1", "J1"), ("Q2", "J2")}
    with pytest.raises(RuntimeError, match="duplicate"):
        benchmark._validate_review_pairs(
            [{"query_id": "Q1", "job_id": "J1"}, {"query_id": "Q1", "job_id": "J1"}],
            ("query_id", "job_id"), expected, "test")
    with pytest.raises(RuntimeError, match="missing=1, unexpected=0"):
        benchmark._validate_review_pairs([{"query_id": "Q1", "job_id": "J1"}],
                                         ("query_id", "job_id"), expected, "test")
    with pytest.raises(RuntimeError, match="missing=1, unexpected=1"):
        benchmark._validate_review_pairs(
            [{"query_id": "Q1", "job_id": "J1"}, {"query_id": "Q3", "job_id": "J3"}],
            ("query_id", "job_id"), expected, "test")


def test_dependency_pin_comparison_uses_pep440_version_equivalence():
    assert benchmark._pin_version_matches("4.0", ["4.0.0"])
    assert not benchmark._pin_version_matches("4.0", ["4.0.1"])
    assert not benchmark._pin_version_matches(None, ["4.0.0"])
