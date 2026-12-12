"""Focused correctness checks for the frozen benchmark evaluator."""

import hashlib
import json
from pathlib import Path

import pytest

from tests.evaluate_skill_extraction_benchmark import evaluate


def _case(example_id, partition, gold, excerpt, acceptable=None):
    return {
        "example_id": example_id,
        "resume_excerpt": excerpt,
        "source_type": "synthetic",
        "difficulty": "easy",
        "evaluation_category": "test_category",
        "proposed_partition": partition,
        "ambiguity_case": False,
        "review_status": "reviewed",
        "human_reviewed_skills": gold,
        "human_reviewed_acceptable_skills": acceptable or [],
        "human_reviewed_unsupported_mentions": [],
        "human_reviewed_alias_mappings": [],
    }


def _write_dataset(tmp_path, cases, *, state="frozen", frozen_gate=False, valid_checksum=True):
    dataset = tmp_path / "dataset.json"
    dataset.write_text(json.dumps({
        "state": state,
        "do_not_evaluate_before_review_and_freeze": frozen_gate,
        "cases": cases,
    }), encoding="utf-8")
    digest = hashlib.sha256(dataset.read_bytes()).hexdigest()
    if not valid_checksum:
        digest = "0" * 64
    dataset.with_suffix(".json.sha256").write_text(digest, encoding="ascii")
    return dataset


def test_counts_deduplicate_predictions_and_separate_partitions(tmp_path, monkeypatch):
    cases = [
        _case("dev-positive", "development_candidate", ["Python"], "deduplicate"),
        _case("dev-empty", "development_candidate", [], "empty"),
        _case("heldout-acceptable", "heldout_candidate", ["Java"], "acceptable", ["JavaScript"]),
        _case("heldout-errors", "heldout_candidate", ["C"], "fp-and-fn"),
    ]
    predictions = {
        "deduplicate": ["Python", "Python"],
        "empty": [],
        "acceptable": ["JavaScript", "JavaScript"],
        "fp-and-fn": ["JavaScript"],
    }

    from preprocessing import skill_extraction_pipeline

    def fake_extract(text, enable_llm=False):
        assert enable_llm is False
        return {"extracted_skills": predictions[text]}

    monkeypatch.setattr(skill_extraction_pipeline, "extract_skills", fake_extract)
    dataset = _write_dataset(tmp_path, cases)
    report = evaluate(dataset, confirm_frozen=True)

    assert (report["overall"]["tp"], report["overall"]["fp"], report["overall"]["fn"]) == (1, 1, 2)
    # The empty/empty negative is a strict exact-set match, though excluded from macro P/R/F1.
    assert report["overall"]["exact_skill_set_matches"] == 2
    assert report["overall"]["negative_examples"] == 1
    assert report["overall"]["negative_false_alarm_examples"] == 0
    assert report["overall"]["eligible_examples_for_macro"] == 3
    assert report["by_partition"]["development_candidate"]["tp"] == 1
    assert report["by_partition"]["development_candidate"]["fp"] == 0
    assert report["by_partition"]["development_candidate"]["fn"] == 0
    heldout = report["by_partition"]["heldout_candidate"]
    assert (heldout["tp"], heldout["fp"], heldout["fn"]) == (0, 1, 2)
    # An acceptable label suppresses FP, but does not count as gold or satisfy strict exact match.
    accepted_case = next(row for row in report["false_negative_examples"] if row["example_id"] == "heldout-acceptable")
    assert accepted_case["fp"] == []
    assert accepted_case["fn"] == ["Java"]
    assert accepted_case["exact_match"] is False


def test_frozen_integrity_requires_explicit_confirmation(tmp_path):
    dataset = _write_dataset(tmp_path, [_case("one", "development_candidate", [], "empty")])
    with pytest.raises(ValueError, match="--confirm-frozen"):
        evaluate(dataset, confirm_frozen=False)


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"state": "draft_not_reviewed_not_frozen"}, "still a draft"),
        ({"valid_checksum": False}, "SHA-256 does not match"),
    ],
)
def test_frozen_integrity_rejects_draft_or_modified_data(tmp_path, kwargs, message):
    dataset = _write_dataset(tmp_path, [_case("one", "development_candidate", [], "empty")], **kwargs)
    with pytest.raises(ValueError, match=message):
        evaluate(dataset, confirm_frozen=True)


def test_frozen_integrity_requires_reviewed_annotation_lists(tmp_path):
    case = _case("one", "development_candidate", [], "empty")
    del case["human_reviewed_acceptable_skills"]
    dataset = _write_dataset(tmp_path, [case])
    with pytest.raises(ValueError, match="missing a reviewed list annotation"):
        evaluate(dataset, confirm_frozen=True)


def test_frozen_integrity_rejects_duplicate_example_ids(tmp_path):
    cases = [
        _case("duplicate", "development_candidate", [], "first"),
        _case("duplicate", "heldout_candidate", [], "second"),
    ]
    dataset = _write_dataset(tmp_path, cases)
    with pytest.raises(ValueError, match="Duplicate example_id"):
        evaluate(dataset, confirm_frozen=True)
