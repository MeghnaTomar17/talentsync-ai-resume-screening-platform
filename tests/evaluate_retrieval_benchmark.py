"""Prepare blinded Phase 2B pools and score only frozen owner-reviewed labels.

Preparation commands fail closed unless active dependency pins, NLTK cleaning,
corpus/index hashes, and the cached model revision match the benchmark manifest.
Model downloads are disabled before any ML library is imported.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import pathlib
import random
import statistics
import sys
import time
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DATA = ROOT / "tests" / "data" / "phase2b"
OUT = ROOT / "evaluation_results" / "phase2b"
MANIFEST = OUT / "corpus_manifest.json"
CONFIG = OUT / "evaluation_config.json"

# Never let a missing local snapshot trigger a large model download.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")


def sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_json(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _pin_version_matches(actual: str | None, expected_versions: list[str]) -> bool:
    """Compare exact pins using PEP 440 normalization, not metadata spelling."""
    if actual is None:
        return False
    from packaging.version import Version

    return any(Version(actual) == Version(expected) for expected in expected_versions)


def dependency_mismatches() -> list[dict[str, str]]:
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name
    import importlib.metadata

    installed = {
        canonicalize_name(dist.metadata["Name"]): dist.version
        for dist in importlib.metadata.distributions()
        if dist.metadata.get("Name")
    }
    mismatches = []
    for filename in ("requirements.txt", "requirements-dev.txt"):
        path = ROOT / filename
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or line.startswith("-"):
                continue
            try:
                requirement = Requirement(line)
            except Exception:
                continue
            if requirement.marker and not requirement.marker.evaluate():
                continue
            versions = [spec.version for spec in requirement.specifier if spec.operator == "=="]
            if not versions:
                continue
            name = canonicalize_name(requirement.name)
            actual = installed.get(name)
            if not _pin_version_matches(actual, versions):
                mismatches.append({"package": requirement.name, "installed": actual or "MISSING",
                                   "required": "==".join(versions), "source": filename})
    return mismatches


def environment_report() -> dict[str, Any]:
    import importlib.metadata
    import nltk
    from preprocessing.text_cleaner import cleaning_mode
    from huggingface_hub.constants import HF_HUB_CACHE

    manifest = load_json(MANIFEST)
    model = manifest["model"]
    model_repo = pathlib.Path(HF_HUB_CACHE) / "models--sentence-transformers--all-MiniLM-L6-v2"
    revision_ref = model_repo / "refs" / "main"
    revision = revision_ref.read_text(encoding="utf-8").strip() if revision_ref.exists() else None
    statuses = {}
    for resource in ("corpora/stopwords", "corpora/wordnet"):
        try:
            nltk.data.find(resource)
            statuses[resource] = True
        except LookupError:
            statuses[resource] = False
    versions = {}
    for package in ("nltk", "sentence-transformers", "faiss-cpu", "numpy", "scikit-learn", "torch"):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = None
    mismatches = dependency_mismatches()
    ready = (not mismatches and cleaning_mode() == "nltk" and all(statuses.values())
             and revision == model["resolved_cached_revision"])
    return {
        "ready_for_retrieval": ready,
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "cleaning_mode": cleaning_mode(),
        "nltk_resources": statuses,
        "versions": versions,
        "pin_mismatches": mismatches,
        "cached_model_revision": revision,
        "expected_cached_model_revision": model["resolved_cached_revision"],
        "model_cache_directory_exists": model_repo.exists(),
        "model_downloads_disabled": os.environ.get("HF_HUB_OFFLINE") == "1" and os.environ.get("TRANSFORMERS_OFFLINE") == "1",
    }


def require_environment() -> dict[str, Any]:
    report = environment_report()
    if not report["ready_for_retrieval"]:
        raise RuntimeError("Retrieval preparation blocked by environment mismatch: "
                           + json.dumps(report, sort_keys=True))
    return report


def load_profiles() -> tuple[dict[str, Any], str]:
    path = DATA / "query_profiles.json"
    payload = load_json(path)
    frozen_hash = load_json(MANIFEST)["synthetic_benchmark_inputs"]["query_profiles_sha256"]
    actual_hash = sha256_file(path)
    if actual_hash != frozen_hash:
        raise RuntimeError("Synthetic query profiles differ from the frozen manifest checksum")
    if len(payload["profiles"]) != 15:
        raise ValueError("Expected exactly 15 frozen recommendation profiles")
    return payload, actual_hash


def load_synthetic_input(filename: str, hash_key: str) -> dict[str, Any]:
    path = DATA / filename
    expected_hash = load_json(MANIFEST)["synthetic_benchmark_inputs"][hash_key]
    if sha256_file(path) != expected_hash:
        raise RuntimeError(f"Synthetic input differs from frozen manifest checksum: {filename}")
    return load_json(path)


def load_jobs() -> list[dict[str, Any]]:
    path = ROOT / "datasets" / "jobs.csv"
    if sha256_file(path) != load_json(MANIFEST)["corpus"]["sha256"]:
        raise RuntimeError("jobs.csv differs from the frozen corpus manifest")
    with path.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    return [{"job_id": f"job-{i:04d}", "ordinal": i,
             "job_title": row.get("Job Title", ""), "job_description": row.get("Job Description", ""),
             "description_group_id": hashlib.sha256(row.get("Job Description", "").encode("utf-8")).hexdigest()}
            for i, row in enumerate(rows)]


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    pos = (len(ordered) - 1) * pct / 100.0
    lo = int(pos)
    hi = min(lo + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)


def _write_csv(path: pathlib.Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_sha256_sidecar(path: pathlib.Path) -> str:
    digest = sha256_file(path)
    path.with_name(path.name + ".sha256").write_text(f"{digest}  {path.name}\n", encoding="utf-8")
    return digest


def prepare_recruiter_review_sheet() -> int:
    """Create the fully judged 5x10 blank worksheet without any system scores."""
    profiles, _ = load_profiles()
    profile_by_id = {p["query_id"]: p for p in profiles["profiles"]}
    candidates = load_synthetic_input("recruiter_candidates.json", "recruiter_candidates_sha256")["candidates"]
    jobs = load_synthetic_input("recruiter_jobs.json", "recruiter_jobs_sha256")["jobs"]
    rows = []
    for job in jobs:
        for candidate in candidates:
            profile = profile_by_id[candidate["query_profile_id"]]
            rows.append({
                "display_order_id": "",
                "job_id": job["job_id"],
                "job_title": job["title"],
                "job_requirements_text": (job["description"] + "\nRequired: " + ", ".join(job["required_skills"])
                                           + "\nPreferred: " + ", ".join(job["preferred_skills"])),
                "candidate_id": candidate["candidate_id"],
                "candidate_profile_text": profile["profile_text"],
                "relevance_grade": "",
                "reviewer_notes": "",
                "review_status": "",
            })
    if len(rows) != 50:
        raise AssertionError(f"Expected 50 recruiter judgments, found {len(rows)}")
    random.Random(load_json(CONFIG)["annotation"]["order_seed"]).shuffle(rows)
    for i, row in enumerate(rows, start=1):
        row["display_order_id"] = f"R{i:03d}"
    review_path = DATA / "recruiter_review.csv"
    _write_csv(review_path, list(rows[0]), rows)
    _write_sha256_sidecar(review_path)
    return len(rows)


def prepare_recommendation_pool() -> dict[str, Any]:
    environment = require_environment()
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    from backend.services.retrieval_service import RetrievalService
    from matching.semantic_matcher import get_embedding, load_model
    from retrieval.faiss_retriever import _INDEX_CACHE, normalize_embeddings
    from preprocessing.text_cleaner import advanced_clean_text
    import psutil

    profile_payload, profile_sha = load_profiles()
    jobs = load_jobs()
    if len(jobs) != 2277:
        raise RuntimeError(f"Expected frozen 2,277-row corpus, got {len(jobs)}")
    metadata_path = ROOT / "faiss_index" / "job_metadata.pkl"
    if sha256_file(ROOT / "faiss_index" / "job_index.faiss") != load_json(MANIFEST)["index"]["faiss_sha256"]:
        raise RuntimeError("FAISS index hash differs from manifest")
    if sha256_file(metadata_path) != load_json(MANIFEST)["index"]["metadata_sha256"]:
        raise RuntimeError("FAISS metadata hash differs from manifest")
    index_dir = ROOT / "faiss_index"
    faiss_service = RetrievalService(index_dir=str(index_dir), backend="faiss", probe=True)
    tfidf_service = RetrievalService(index_dir=str(index_dir), backend="tfidf", probe=False)

    proc = psutil.Process()
    rss_before = proc.memory_info().rss
    t0 = time.perf_counter()
    if not faiss_service.ensure_index():
        raise RuntimeError(f"FAISS index could not be loaded: {faiss_service.status()}")
    index_load_ms = (time.perf_counter() - t0) * 1000
    rss_after_index = proc.memory_info().rss
    t0 = time.perf_counter()
    model = load_model()
    model_load_ms = (time.perf_counter() - t0) * 1000
    rss_after_model = proc.memory_info().rss
    if model.get_sentence_embedding_dimension() != 384:
        raise RuntimeError("Cached model dimension differs from the frozen index")

    # Reuse the validated in-process cache loaded by ensure_index(); avoid an
    # unnecessary second mmap/read of the full shipped index and metadata.
    index, metadata = _INDEX_CACHE[str(index_dir.resolve())]
    vectors = np.asarray(index.reconstruct_n(0, index.ntotal), dtype=np.float32)
    cleaned_docs = [m["cleaned_description"] for m in metadata]
    by_idx = {j["ordinal"]: j for j in jobs}
    query_results: dict[str, Any] = {}
    timing_samples: dict[str, list[float]] = {"A": [], "B": [], "C": []}
    oracle_checks = []

    def run_system(system: str, query_clean: str) -> list[dict[str, Any]]:
        if system == "A":
            found = tfidf_service.retrieve_jobs(query_clean, k=5)
            return [{"job_id": f"job-{int(x['index']):04d}", "score": float(x["semantic_score"])} for x in found]
        if system == "B":
            found = faiss_service.retrieve_jobs(query_clean, k=5)
            return [{"job_id": f"job-{int(x['index']):04d}", "score": float(x["semantic_score"])} for x in found]
        vectorizer = TfidfVectorizer(stop_words="english")
        matrix = vectorizer.fit_transform([query_clean, *cleaned_docs])
        scores = cosine_similarity(matrix[0:1], matrix[1:]).flatten()
        order = sorted(range(len(scores)), key=lambda i: (-float(scores[i]), i))[:5]
        return [{"job_id": f"job-{i:04d}", "score": float(scores[i]) * 100.0} for i in order]

    for profile in profile_payload["profiles"]:
        raw = profile["profile_text"]
        query_clean = advanced_clean_text(raw)
        if not query_clean.strip():
            raise ValueError(f"Empty cleaned query for {profile['query_id']}")
        systems: dict[str, list[dict[str, Any]]] = {}
        for system in ("A", "B", "C"):
            for _ in range(5):
                run_system(system, query_clean)
            elapsed = []
            for _ in range(20):
                start = time.perf_counter()
                results = run_system(system, query_clean)
                elapsed.append((time.perf_counter() - start) * 1000)
            timing_samples[system].extend(elapsed)
            systems[system] = run_system(system, query_clean)

        query_vector = normalize_embeddings(np.asarray(get_embedding(query_clean), dtype=np.float32).reshape(1, -1))
        exact_scores = (vectors @ query_vector[0]).astype(float)
        exact_order = sorted(range(len(exact_scores)), key=lambda i: (-exact_scores[i], i))[:5]
        exact = [{"job_id": f"job-{i:04d}", "score": float(exact_scores[i]) * 100.0} for i in exact_order]
        faiss_ids = [item["job_id"] for item in systems["B"]]
        exact_ids = [item["job_id"] for item in exact]
        oracle_checks.append({"query_id": profile["query_id"],
                              "top5_set_equal": set(faiss_ids) == set(exact_ids),
                              "top5_order_equal": faiss_ids == exact_ids,
                              "faiss_top5": faiss_ids, "exact_cosine_top5": exact_ids})
        query_results[profile["query_id"]] = {
            "role": profile["target_role"],
            "experience_level": profile["experience_level"],
            "A_production_tfidf": systems["A"],
            "B_production_faiss": systems["B"],
            "C_shared_clean_input_tfidf": systems["C"],
            "D_exact_cosine_oracle": exact,
        }

    # Build blinded unique-description judgments. System identities/ranks/scores
    # remain only in the provenance file below.
    review_rows = []
    for profile in profile_payload["profiles"]:
        qid = profile["query_id"]
        seen_groups: set[str] = set()
        # Selection order is deterministic but removed before the worksheet is shuffled.
        for system_key in ("A_production_tfidf", "B_production_faiss", "C_shared_clean_input_tfidf"):
            for result in query_results[qid][system_key]:
                job = by_idx[int(result["job_id"].split("-")[1])]
                group = job["description_group_id"]
                if group in seen_groups:
                    continue
                seen_groups.add(group)
                review_rows.append({
                    "query_id": qid,
                    "candidate_profile_text": profile["profile_text"],
                    "job_id": job["job_id"],
                    "job_title": job["job_title"],
                    "job_description": job["job_description"],
                    "description_group_id": group,
                    "relevance_grade": "",
                    "reviewer_notes": "",
                    "review_status": "",
                })

    # Add title-based anchor examples selected before seeing the ranking output.
    # These are candidates for human review, never automatically labelled.
    anchor_plan = load_json(CONFIG)["recommendation"]["independent_title_anchors"]["by_query"]
    query_groups: dict[str, set[str]] = {}
    for row in review_rows:
        query_groups.setdefault(row["query_id"], set()).add(row["description_group_id"])
    anchor_provenance: list[dict[str, Any]] = []
    for qid, title_choices in anchor_plan.items():
        profile = next(item for item in profile_payload["profiles"] if item["query_id"] == qid)
        for selection_kind, title_key in (("plausible_title_candidate", "plausible_title"),
                                          ("contrast_title_candidate", "contrast_title")):
            title = title_choices[title_key]
            matches = [job for job in jobs if job["job_title"].strip().casefold() == title.strip().casefold()]
            if not matches:
                raise RuntimeError(f"Frozen anchor title has no corpus match for {qid}: {title}")
            selected = matches[0]  # stable earliest CSV ordinal, independent of rank scores
            group = selected["description_group_id"]
            already_present = group in query_groups.setdefault(qid, set())
            anchor_provenance.append({"query_id": qid, "selection_kind": selection_kind,
                                      "selected_job_id": selected["job_id"], "selected_title": title,
                                      "description_group_id": group,
                                      "already_present_in_ranked_union": already_present})
            if not already_present:
                review_rows.append({
                    "query_id": qid,
                    "candidate_profile_text": profile["profile_text"],
                    "job_id": selected["job_id"],
                    "job_title": selected["job_title"],
                    "job_description": selected["job_description"],
                    "description_group_id": group,
                    "relevance_grade": "",
                    "reviewer_notes": "",
                    "review_status": "",
                })
                query_groups[qid].add(group)

    # Fail closed if grouping or worksheet construction accidentally omits any
    # distinct top-five result from A/B/C.
    worksheet_groups: dict[str, set[str]] = {}
    for row in review_rows:
        worksheet_groups.setdefault(row["query_id"], set()).add(row["description_group_id"])
    for qid, results in query_results.items():
        required = {by_idx[int(item["job_id"].split("-")[1])]["description_group_id"]
                    for system in ("A_production_tfidf", "B_production_faiss", "C_shared_clean_input_tfidf")
                    for item in results[system]}
        omitted = required - worksheet_groups.get(qid, set())
        if omitted:
            raise AssertionError(f"Recommendation worksheet omitted system top-five groups for {qid}: {len(omitted)}")
    random.Random(load_json(CONFIG)["annotation"]["order_seed"]).shuffle(review_rows)
    for i, row in enumerate(review_rows, start=1):
        row["display_order_id"] = f"J{i:03d}"
    fields = ["display_order_id", "query_id", "candidate_profile_text", "job_id", "job_title",
              "job_description", "description_group_id", "relevance_grade", "reviewer_notes", "review_status"]
    recommendation_sheet = DATA / "recommendation_review.csv"
    _write_csv(recommendation_sheet, fields, review_rows)
    recommendation_sheet_sha = _write_sha256_sidecar(recommendation_sheet)

    latency = {system: {"warm_search_p50_ms": percentile(values, 50),
                        "warm_search_p95_ms": percentile(values, 95),
                        "warm_calls": len(values)} for system, values in timing_samples.items()}
    provenance = {
        "benchmark_id": "talentsync-phase2b-retrieval-ranking-v1",
        "corpus_sha256": load_json(MANIFEST)["corpus"]["sha256"],
        "query_profiles_sha256": profile_sha,
        "query_count": len(profile_payload["profiles"]),
        "unique_query_description_judgments": len(review_rows),
        "independent_title_anchor_candidates": anchor_provenance,
        "independent_title_anchor_count": len(anchor_provenance),
        "independent_title_anchor_rows_added": sum(not x["already_present_in_ranked_union"] for x in anchor_provenance),
        "distinct_system_top5_groups_all_in_worksheet": True,
        "recommendation_review_sha256": recommendation_sheet_sha,
        "pool_target": load_json(CONFIG)["recommendation"]["pool_target_unique_query_description_judgments"],
        "system_outputs_are_for_evaluation_only": True,
        "systems": query_results,
        "exact_cosine_index_correctness": oracle_checks,
        "oracle_queries_with_equal_top5_sets": sum(x["top5_set_equal"] for x in oracle_checks),
        "oracle_queries_with_equal_top5_order": sum(x["top5_order_equal"] for x in oracle_checks),
        "latency": latency,
        "cold_initialization_ms": {"faiss_probe_and_index_metadata_load": index_load_ms,
                                   "cached_model_load_no_download": model_load_ms},
        "rss_bytes": {"before_index": rss_before, "after_index": rss_after_index, "after_model": rss_after_model},
        "index_bytes": (ROOT / "faiss_index" / "job_index.faiss").stat().st_size,
        "metadata_bytes": metadata_path.stat().st_size,
        "limits": ["This is an unjudged pool; no relevance metrics are calculated here.",
                   "Exact cosine is an index-correctness oracle, not an independent relevance system.",
                   "Cold process startup is not measured by this in-process timer."]
    }
    provenance_path = OUT / "recommendation_pool_provenance.json"
    provenance_path.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    provenance_sha = _write_sha256_sidecar(provenance_path)
    return {"query_count": 15, "unique_query_description_judgments": len(review_rows),
            "independent_title_anchor_candidates": len(anchor_provenance),
            "independent_title_anchor_rows_added": provenance["independent_title_anchor_rows_added"],
            "recommendation_review_sha256": recommendation_sheet_sha,
            "provenance_sha256": provenance_sha,
            "target": provenance["pool_target"], "oracle_queries_equal_top5_sets": provenance["oracle_queries_with_equal_top5_sets"]}


def prepare_recruiter_pool() -> dict[str, int]:
    require_environment()
    from preprocessing.text_cleaner import advanced_clean_text
    from backend.services.analysis_service import AnalysisService, ranking_key
    from backend.services.ats_service import ATSService
    from backend.services.retrieval_service import RetrievalService
    from backend.services.skill_service import SkillService

    profile_payload, profile_sha = load_profiles()
    profile_by_id = {p["query_id"]: p for p in profile_payload["profiles"]}
    jobs = load_synthetic_input("recruiter_jobs.json", "recruiter_jobs_sha256")["jobs"]
    candidates = load_synthetic_input("recruiter_candidates.json", "recruiter_candidates_sha256")["candidates"]
    semantic_service = RetrievalService(backend="faiss", probe=False)
    tfidf_service = RetrievalService(backend="tfidf", probe=False)
    analysis = AnalysisService(SkillService(), semantic_service, ATSService())
    by_job: dict[str, Any] = {}

    for job in jobs:
        full_job_text = "\n".join([job["title"], job["description"],
                                    "Required skills: " + ", ".join(job["required_skills"]),
                                    "Preferred skills: " + ", ".join(job["preferred_skills"])])
        scores = []
        for candidate in candidates:
            profile = profile_by_id[candidate["query_profile_id"]]
            combined = analysis.score_for_job(profile["profile_text"], full_job_text,
                                               job["required_skills"], job["preferred_skills"])
            if combined.get("semantic_method") != "embedding":
                raise RuntimeError(f"Expected semantic embeddings for {job['job_id']}/{candidate['candidate_id']}; "
                                   f"got {combined.get('semantic_method')!r}")
            tfidf, method = tfidf_service.score_job_description_with_method(
                advanced_clean_text(profile["profile_text"]), advanced_clean_text(full_job_text))
            if method != "tfidf":
                raise AssertionError("TF-IDF-only candidate comparison did not use TF-IDF")
            scores.append({"candidate_id": candidate["candidate_id"],
                           "semantic_score": combined["semantic_score"],
                           "semantic_method": combined["semantic_method"],
                           "tfidf_score": tfidf,
                           "ats_score": combined["ats_score"],
                           "skill_overlap_score": combined["skill_overlap_score"],
                           "quality_score": combined["quality_score"]})
        by_job[job["job_id"]] = {
            "semantic_only": sorted(scores, key=lambda x: (-x["semantic_score"], x["candidate_id"])),
            "tfidf_only": sorted(scores, key=lambda x: (-x["tfidf_score"], x["candidate_id"])),
            "production_combined_ats": sorted(scores, key=lambda x: ranking_key(
                x["ats_score"], x["skill_overlap_score"], x["semantic_score"], x["candidate_id"])),
        }

    # Full matrix worksheet contains source text and blank judgments only.
    review_rows = []
    for job in jobs:
        for candidate in candidates:
            profile = profile_by_id[candidate["query_profile_id"]]
            review_rows.append({
                "job_id": job["job_id"], "job_title": job["title"],
                "job_requirements_text": job["description"] + "\nRequired: " + ", ".join(job["required_skills"])
                                         + "\nPreferred: " + ", ".join(job["preferred_skills"]),
                "candidate_id": candidate["candidate_id"], "candidate_profile_text": profile["profile_text"],
                "relevance_grade": "", "reviewer_notes": "", "review_status": "",
            })
    random.Random(load_json(CONFIG)["annotation"]["order_seed"]).shuffle(review_rows)
    for i, row in enumerate(review_rows, start=1):
        row["display_order_id"] = f"R{i:03d}"
    fields = ["display_order_id", "job_id", "job_title", "job_requirements_text", "candidate_id",
              "candidate_profile_text", "relevance_grade", "reviewer_notes", "review_status"]
    recruiter_sheet = DATA / "recruiter_review.csv"
    _write_csv(recruiter_sheet, fields, review_rows)
    recruiter_sheet_sha = _write_sha256_sidecar(recruiter_sheet)
    provenance = {"benchmark_id": "talentsync-phase2b-retrieval-ranking-v1",
                  "query_profiles_sha256": profile_sha, "judgment_pairs": 50,
                  "recruiter_review_sha256": recruiter_sheet_sha,
                  "system_outputs_are_for_evaluation_only": True, "systems": by_job,
                  "note": "Complete 5-job x 10-candidate matrix; no relevance metrics calculated before reviewed labels are frozen."}
    provenance_path = OUT / "recruiter_pool_provenance.json"
    provenance_path.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    provenance_sha = _write_sha256_sidecar(provenance_path)
    if len(review_rows) != 50 or any(row["relevance_grade"] or row["review_status"] for row in review_rows):
        raise AssertionError("Recruiter review worksheet must contain 50 blank, unscored judgments")
    return {"jobs": len(jobs), "candidates": len(candidates), "judgment_pairs": len(review_rows)}


def _load_frozen_reviews(name: str, expected_rows: int | None) -> list[dict[str, str]]:
    path = DATA / name
    sidecar = DATA / f"{name}.sha256"
    if not path.exists() or not sidecar.exists():
        raise RuntimeError(f"Missing reviewed judgment CSV or SHA-256 sidecar: {path.name}")
    expected_hash = sidecar.read_text(encoding="utf-8").strip().split()[0]
    actual_hash = sha256_file(path)
    if actual_hash != expected_hash:
        raise RuntimeError(f"Frozen judgment checksum mismatch for {path.name}")
    with path.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    if expected_rows is not None and len(rows) != expected_rows:
        raise RuntimeError(f"Expected {expected_rows} reviewed rows in {path.name}; found {len(rows)}")
    if not rows:
        raise RuntimeError(f"Expected reviewed rows in {path.name}; found an empty file")
    for row in rows:
        if row.get("review_status", "").strip().lower() != "approved":
            raise RuntimeError(f"Every judgment in {path.name} must have review_status=approved")
        if row.get("relevance_grade", "") not in {"0", "1", "2", "3"}:
            raise RuntimeError(f"Invalid or blank relevance_grade in {path.name}")
    return rows


def _validate_review_pairs(
    rows: list[dict[str, str]], columns: tuple[str, str], expected_pairs: set[tuple[str, str]], label: str
) -> None:
    actual_list = [(row[columns[0]], row[columns[1]]) for row in rows]
    actual = set(actual_list)
    if len(actual) != len(actual_list):
        raise RuntimeError(f"{label} review contains duplicate query/document pairs")
    if actual != expected_pairs:
        missing = len(expected_pairs - actual)
        unexpected = len(actual - expected_pairs)
        raise RuntimeError(f"{label} review partition mismatch: missing={missing}, unexpected={unexpected}")


def score_frozen_reviews() -> dict[str, Any]:
    from tests.retrieval_benchmark_metrics import (
        average_precision_full, hit_rate_at_k, judged_coverage_at_k,
        judged_recall_at_k, mrr_at_k, ndcg_at_k, paired_bootstrap_ci, precision_at_k,
    )

    rec_reviews = _load_frozen_reviews("recommendation_review_final.csv", None)
    rec_provenance = load_json(OUT / "recommendation_pool_provenance.json")
    profile_payload, _ = load_profiles()
    profiles = {p["query_id"]: p for p in profile_payload["profiles"]}
    corpus_jobs = load_jobs()
    group_by_id = {j["job_id"]: j["description_group_id"] for j in corpus_jobs}
    expected_recommendation_pairs: set[tuple[str, str]] = set()
    for qid, payload in rec_provenance["systems"].items():
        for system in ("A_production_tfidf", "B_production_faiss", "C_shared_clean_input_tfidf"):
            expected_recommendation_pairs.update(
                (qid, group_by_id[item["job_id"]]) for item in payload[system]
            )
    expected_recommendation_pairs.update(
        (item["query_id"], item["description_group_id"])
        for item in rec_provenance["independent_title_anchor_candidates"]
    )
    _validate_review_pairs(rec_reviews, ("query_id", "description_group_id"),
                           expected_recommendation_pairs, "Recommendation")
    rec_qrels: dict[str, dict[str, int]] = {}
    for row in rec_reviews:
        rec_qrels.setdefault(row["query_id"], {})[row["description_group_id"]] = int(row["relevance_grade"])
    systems = ["A_production_tfidf", "B_production_faiss", "C_shared_clean_input_tfidf"]
    rec_metrics: dict[str, Any] = {"per_query": {}, "by_role": {}, "aggregate": {}, "paired_differences": {}}
    per_system_query: dict[str, dict[str, dict[str, float | None]]] = {s: {} for s in systems}
    for qid, payload in rec_provenance["systems"].items():
        grades = rec_qrels[qid]
        for system in systems:
            ranking = [x["job_id"] for x in payload[system]]
            query_scores = {
                "P@1": precision_at_k(ranking, grades, 1, duplicate_groups=group_by_id),
                "P@3": precision_at_k(ranking, grades, 3, duplicate_groups=group_by_id),
                "P@5": precision_at_k(ranking, grades, 5, duplicate_groups=group_by_id),
                "judged_coverage@5": judged_coverage_at_k(ranking, grades, 5, duplicate_groups=group_by_id),
                "judged_Recall@5": judged_recall_at_k(ranking, grades, 5, duplicate_groups=group_by_id),
                "MRR@5": mrr_at_k(ranking, grades, 5, duplicate_groups=group_by_id),
                "NDCG@5": ndcg_at_k(ranking, grades, 5, duplicate_groups=group_by_id),
                "HitRate@5": hit_rate_at_k(ranking, grades, 5, duplicate_groups=group_by_id),
            }
            per_system_query[system][qid] = query_scores
            rec_metrics["per_query"].setdefault(qid, {})[system] = query_scores

    metric_names = ("P@1", "P@3", "P@5", "judged_coverage@5", "judged_Recall@5", "MRR@5", "NDCG@5", "HitRate@5")
    for system in systems:
        rec_metrics["aggregate"][system] = {}
        for metric in metric_names:
            vals = [x[metric] for x in per_system_query[system].values() if x[metric] is not None]
            rec_metrics["aggregate"][system][metric] = statistics.mean(vals) if vals else None
            rec_metrics["aggregate"][system].setdefault("excluded_no_relevant_query_count", 0)
            if metric in ("judged_Recall@5", "MRR@5", "NDCG@5"):
                rec_metrics["aggregate"][system]["excluded_no_relevant_query_count"] = sum(
                    x[metric] is None for x in per_system_query[system].values())
    role_members: dict[str, list[str]] = {}
    for qid, profile in profiles.items():
        role_members.setdefault(profile["target_role"], []).append(qid)
    for role, qids in role_members.items():
        rec_metrics["by_role"][role] = {}
        for system in systems:
            rec_metrics["by_role"][role][system] = {
                metric: (statistics.mean(vals) if vals else None)
                for metric in metric_names
                for vals in [[per_system_query[system][qid][metric] for qid in qids
                              if per_system_query[system][qid][metric] is not None]]
            }
    for left, right in ((systems[0], systems[1]), (systems[0], systems[2]), (systems[1], systems[2])):
        rec_metrics["paired_differences"][f"{left}_minus_{right}"] = {}
        for metric in ("P@5", "NDCG@5"):
            a = {q: scores[metric] for q, scores in per_system_query[left].items()}
            b = {q: scores[metric] for q, scores in per_system_query[right].items()}
            strata = {q: profiles[q]["target_role"] for q in profiles}
            try:
                diff = paired_bootstrap_ci(a, b, resamples=2000, seed=20261212, strata=strata)
                diff["absolute_percentage_point_difference"] = 100 * float(diff["mean_difference"])
                baseline = rec_metrics["aggregate"][right][metric]
                diff["relative_percent_change"] = (100 * (float(rec_metrics["aggregate"][left][metric]) - baseline) / abs(baseline)
                                                    if baseline not in (None, 0) else None)
                rec_metrics["paired_differences"][f"{left}_minus_{right}"][metric] = diff
            except ValueError as exc:
                rec_metrics["paired_differences"][f"{left}_minus_{right}"][metric] = {"unavailable": str(exc)}

    recruiter_prov = load_json(OUT / "recruiter_pool_provenance.json")
    rec_jobs = load_synthetic_input("recruiter_jobs.json", "recruiter_jobs_sha256")["jobs"]
    recruiter_candidates = load_synthetic_input("recruiter_candidates.json", "recruiter_candidates_sha256")["candidates"]
    recruiter_reviews = _load_frozen_reviews("recruiter_review_final.csv", 50)
    expected_recruiter_pairs = {
        (job["job_id"], candidate["candidate_id"])
        for job in rec_jobs for candidate in recruiter_candidates
    }
    _validate_review_pairs(recruiter_reviews, ("job_id", "candidate_id"),
                           expected_recruiter_pairs, "Recruiter")
    recruiter_qrels: dict[str, dict[str, int]] = {}
    for row in recruiter_reviews:
        recruiter_qrels.setdefault(row["job_id"], {})[row["candidate_id"]] = int(row["relevance_grade"])
    recruiter_metrics: dict[str, Any] = {"per_job": {}, "aggregate": {}, "paired_differences": {}}
    recruiter_systems = ("semantic_only", "tfidf_only", "production_combined_ats")
    job_profiles: dict[str, dict[str, dict[str, float | None]]] = {s: {} for s in recruiter_systems}
    for job_id, payload in recruiter_prov["systems"].items():
        grades = recruiter_qrels[job_id]
        for system in recruiter_systems:
            ranking = [x["candidate_id"] for x in payload[system]]
            values = {"P@1": precision_at_k(ranking, grades, 1),
                      "P@3": precision_at_k(ranking, grades, 3),
                      "P@5": precision_at_k(ranking, grades, 5),
                      "judged_Recall@1": judged_recall_at_k(ranking, grades, 1),
                      "judged_Recall@3": judged_recall_at_k(ranking, grades, 3),
                      "judged_Recall@5": judged_recall_at_k(ranking, grades, 5),
                      "judged_Recall@10": judged_recall_at_k(ranking, grades, 10),
                      "MRR_full": mrr_at_k(ranking, grades, len(ranking)),
                      "NDCG@5": ndcg_at_k(ranking, grades, 5),
                      "MAP_full": average_precision_full(ranking, grades, fully_judged=True)}
            job_profiles[system][job_id] = values
            recruiter_metrics["per_job"].setdefault(job_id, {})[system] = values
    for system in recruiter_systems:
        recruiter_metrics["aggregate"][system] = {
            metric: (statistics.mean(vals) if vals else None)
            for metric in ("P@1", "P@3", "P@5", "judged_Recall@1", "judged_Recall@3", "judged_Recall@5",
                           "judged_Recall@10", "MRR_full", "NDCG@5", "MAP_full")
            for vals in [[job_profiles[system][jid][metric] for jid in job_profiles[system]
                          if job_profiles[system][jid][metric] is not None]]
        }
    for left, right in ((recruiter_systems[0], recruiter_systems[1]),
                        (recruiter_systems[0], recruiter_systems[2]),
                        (recruiter_systems[1], recruiter_systems[2])):
        recruiter_metrics["paired_differences"][f"{left}_minus_{right}"] = {}
        for metric in ("MRR_full", "NDCG@5", "MAP_full"):
            try:
                recruiter_metrics["paired_differences"][f"{left}_minus_{right}"][metric] = paired_bootstrap_ci(
                    {q: v[metric] for q, v in job_profiles[left].items()},
                    {q: v[metric] for q, v in job_profiles[right].items()},
                    resamples=2000, seed=20261212,
                )
            except ValueError as exc:
                recruiter_metrics["paired_differences"][f"{left}_minus_{right}"][metric] = {"unavailable": str(exc)}

    result = {
        "status": "scored_from_frozen_owner_approved_judgments",
        "recommendation": rec_metrics,
        "recruiter": recruiter_metrics,
        "limitations": ["Recommendation Recall is judged-pool recall, not full-corpus recall.",
                        "Recruiter intervals resample only five synthetic job queries and will be highly uncertain.",
                        "Synthetic owner-reviewed labels are an engineering benchmark, not real-world accuracy."]
    }
    (OUT / "retrieval_metrics.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return {"recommendation_queries": len(rec_qrels), "recruiter_jobs": len(recruiter_qrels),
            "result_file": "evaluation_results/phase2b/retrieval_metrics.json"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-environment", action="store_true", help="Check pins, NLTK, and cached model revision only")
    parser.add_argument("--prepare-recruiter-review-sheet", action="store_true", help="Write blank 50-pair recruiter worksheet only")
    parser.add_argument("--prepare-recommendations", action="store_true", help="Run A/B/C/D candidate retrieval and create blinded pool")
    parser.add_argument("--prepare-recruiter-pool", action="store_true", help="Run three recruiter rankers and create blinded matrix")
    parser.add_argument("--score-reviewed", action="store_true", help="Calculate metrics only after frozen reviewed CSVs exist")
    parser.add_argument("--confirm-frozen", action="store_true", help="Required with --score-reviewed")
    args = parser.parse_args()

    if args.check_environment:
        report = environment_report()
        print(json.dumps(report, indent=2))
        return 0 if report["ready_for_retrieval"] else 2
    if args.prepare_recruiter_review_sheet:
        print(json.dumps({"recruiter_judgment_rows": prepare_recruiter_review_sheet()}, indent=2))
        return 0
    if args.prepare_recommendations:
        print(json.dumps(prepare_recommendation_pool(), indent=2))
        return 0
    if args.prepare_recruiter_pool:
        print(json.dumps(prepare_recruiter_pool(), indent=2))
        return 0
    if args.score_reviewed:
        if not args.confirm_frozen:
            raise SystemExit("Refusing to score labels without --confirm-frozen")
        print(json.dumps(score_frozen_reviews(), indent=2))
        return 0
    parser.error("choose one operation")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
