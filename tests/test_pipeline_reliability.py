"""
Phase 2: PDF validation, extraction failures, retrieval fallback,
readiness, scoring guards and safe error responses.
"""

import math
import pickle
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

import fitz

import backend.main as main
from backend.core.config import settings
from backend.services.retrieval_service import RetrievalService
from matching.ats_scorer import SCORING_VERSION, bounded_component, calculate_final_ats_score


LONG_TEXT = "Python developer with Docker and PostgreSQL experience. " * 30


def pdf_bytes(pages=1, text=LONG_TEXT, encrypt=False, image_only=False):
    doc = fitz.open()
    for _ in range(pages):
        page = doc.new_page()
        if image_only:
            page.draw_rect(fitz.Rect(50, 50, 300, 300), color=(0, 0, 0), fill=(0.5, 0.5, 0.5))
        elif text:
            page.insert_textbox(fitz.Rect(40, 40, 560, 800), text, fontsize=9)
    options = {}
    if encrypt:
        options = dict(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="secret", owner_pw="secret")
    data = doc.tobytes(**options)
    doc.close()
    return data


def upload(client, content, name="resume.pdf", ocr=False):
    return client.post(
        f"/upload_resume?enable_ocr={'true' if ocr else 'false'}",
        files={"file": (name, content, "application/pdf")},
    )


# ------------------------------------------------------------------
# Upload validation
# ------------------------------------------------------------------

@pytest.mark.parametrize("content, status, code", [
    (b"", 400, "empty_file"),
    (b"hello, I am a text file renamed to pdf", 415, "not_a_pdf"),
    (b"%PDF-1.7\n this is not really a pdf", 400, "pdf_corrupted"),
])
def test_invalid_files_are_rejected_with_codes(client, content, status, code):
    response = upload(client, content)
    assert response.status_code == status
    body = response.json()
    assert body["success"] is False
    assert body["error_code"] == code


def test_encrypted_pdf_is_rejected(client):
    response = upload(client, pdf_bytes(encrypt=True))
    assert response.status_code == 400
    assert response.json()["error_code"] == "pdf_encrypted"


def test_too_many_pages_is_rejected(client):
    response = upload(client, pdf_bytes(pages=settings.max_pdf_pages + 1))
    assert response.status_code == 400
    assert response.json()["error_code"] == "pdf_too_many_pages"


def test_oversized_file_is_rejected(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 0)
    response = upload(client, pdf_bytes())
    assert response.status_code == 413
    assert response.json()["error_code"] == "file_too_large"


def test_extension_is_only_a_hint(client):
    # A real PDF with a wrong extension is accepted; a fake .pdf is not
    assert upload(client, pdf_bytes(), name="resume.bin").status_code == 200
    assert upload(client, b"not a pdf", name="resume.pdf").status_code == 415


# ------------------------------------------------------------------
# Extraction failures are not reported as success
# ------------------------------------------------------------------

def test_blank_pdf_returns_no_text_error(client):
    response = upload(client, pdf_bytes(text=""))
    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert body["error_code"] == "pdf_no_text"


def test_scanned_pdf_without_ocr_explains_the_problem(client):
    response = upload(client, pdf_bytes(image_only=True), ocr=False)
    assert response.status_code == 422
    assert "scanned" in response.json()["message"]


def test_scanned_pdf_with_failing_ocr_is_an_error(client, monkeypatch):
    from pdf_parser import extraction_pipeline
    monkeypatch.setattr(extraction_pipeline.ExtractionPipeline, "__init__",
                        _pipeline_with_fake_ocr(lambda path, max_pages=None, time_budget_seconds=None: {
                            "text": "", "parser": "easyocr", "success": False, "ocr_used": True}))
    response = upload(client, pdf_bytes(image_only=True), ocr=True)
    assert response.status_code == 422
    assert "OCR" in response.json()["message"]


def _pipeline_with_fake_ocr(fake):
    original = __import__("pdf_parser.extraction_pipeline", fromlist=["x"]).ExtractionPipeline.__init__

    def init(self, enable_ocr=True, max_ocr_pages=None, ocr_time_budget_seconds=None):
        original(self, enable_ocr=enable_ocr, max_ocr_pages=max_ocr_pages,
                 ocr_time_budget_seconds=ocr_time_budget_seconds)
        self.ocr_parser = ("EasyOCR", fake)
    return init


def test_good_pdf_metadata_is_structured(client):
    response = upload(client, pdf_bytes(pages=2))
    assert response.status_code == 200
    meta = response.json()["data"]["extraction_metadata"]
    for key in ("parser_used", "page_count", "word_count", "character_count", "ocr_used",
                "warnings", "recommendations", "extraction_status", "quality_indicator", "parser_version"):
        assert key in meta
    assert meta["page_count"] == 2
    assert meta["extraction_status"] == "ok"


def test_partially_scanned_pdf_warns(client):
    doc = fitz.open()
    doc.new_page().insert_textbox(fitz.Rect(40, 40, 560, 800), LONG_TEXT, fontsize=9)
    doc.new_page().draw_rect(fitz.Rect(50, 50, 300, 300), fill=(0.5, 0.5, 0.5))
    content = doc.tobytes()
    response = upload(client, content)
    assert response.status_code == 200
    meta = response.json()["data"]["extraction_metadata"]
    assert meta["pages_without_text"] == [2]
    assert meta["extraction_status"] == "partial"
    assert any("no text layer" in w for w in meta["warnings"])
    assert meta["recommendations"]


def test_uploaded_file_is_deleted_even_when_parsing_fails(client, tmp_path, monkeypatch):
    monkeypatch.setattr(main.resume_service, "upload_dir", tmp_path)
    upload(client, pdf_bytes(text=""))
    assert list(tmp_path.iterdir()) == []


# ------------------------------------------------------------------
# Retrieval and readiness
# ------------------------------------------------------------------

def test_empty_query_returns_no_jobs():
    service = RetrievalService(backend="tfidf")
    assert service.retrieve_jobs("   ") == []


def test_tfidf_mode_is_reported_explicitly():
    service = RetrievalService(backend="tfidf")
    jobs = service.retrieve_jobs("python django developer rest api", k=3)
    assert len(jobs) == 3
    assert {job["retrieval_method"] for job in jobs} == {"tfidf"}
    assert all(0 <= job["semantic_score"] <= 100 for job in jobs)
    score, method = service.score_job_description_with_method("python django", "django python developer")
    assert method == "tfidf" and 0 <= score <= 100
    assert service.status()["active_mode"] == "tfidf"


def test_crashing_faiss_probe_falls_back_to_tfidf(monkeypatch):
    # Simulates the native crash seen on Windows: the child process dies.
    from backend.services import retrieval_service as module
    monkeypatch.setattr(module, "_PROBE_CODE", "import os; os._exit(139)")
    service = RetrievalService(probe=True)
    jobs = service.retrieve_jobs("python django developer", k=2)
    assert jobs and jobs[0]["retrieval_method"] == "tfidf"
    status = service.status()
    assert status["faiss"] == "unavailable"
    assert status["active_mode"] == "tfidf"
    assert "exit code 139" in status["reason"]


def test_index_metadata_mismatch_is_detected(tmp_path):
    faiss = pytest.importorskip("faiss")
    import numpy as np
    index = faiss.IndexFlatIP(settings.embedding_dimension)
    index.add(np.eye(3, settings.embedding_dimension, dtype="float32"))
    faiss.write_index(index, str(tmp_path / "job_index.faiss"))
    with open(tmp_path / "job_metadata.pkl", "wb") as handle:
        pickle.dump([{"job_title": "only one"}], handle)

    service = RetrievalService(index_dir=str(tmp_path), probe=False)
    assert service.ensure_index() is False
    status = service.status()
    assert status["index"] == "invalid"
    assert "3 vectors but metadata has 1" in status["reason"]


def test_missing_index_is_reported(tmp_path):
    pytest.importorskip("faiss")
    service = RetrievalService(index_dir=str(tmp_path), probe=False)
    assert service.ensure_index() is False
    assert service.status()["index"] == "missing"


def test_shipped_index_is_valid():
    pytest.importorskip("faiss")
    service = RetrievalService(probe=False)
    assert service.ensure_index() is True
    assert service.status()["index"] == "valid"


def test_shipped_index_was_built_with_the_current_text_cleaning():
    # The index stores each job's cleaned text; queries are cleaned the same way
    # at runtime. If they differ, retrieval compares differently prepared text.
    from preprocessing.text_cleaner import advanced_clean_text, cleaning_mode
    if cleaning_mode() != "nltk":
        pytest.skip("NLTK corpora not installed (python -m nltk.downloader stopwords wordnet)")
    with open(Path(__file__).resolve().parent.parent / "faiss_index" / "job_metadata.pkl", "rb") as handle:
        metadata = pickle.load(handle)
    sample = metadata[::50]
    assert all(advanced_clean_text(str(m["job_description"])) == m["cleaned_description"] for m in sample)


@pytest.mark.parametrize("mode, expected", [("nltk", "ready"), ("fallback", "degraded")])
def test_readiness_reports_text_cleaning_mismatch(client, monkeypatch, mode, expected):
    import backend.main as main
    import preprocessing.text_cleaner as cleaner
    monkeypatch.setattr(cleaner, "cleaning_mode", lambda: mode)
    monkeypatch.setattr(main.retrieval_service, "status", lambda check=False: {
        "configured_backend": "faiss", "faiss": "available", "index": "valid", "active_mode": "faiss",
        "embedding_model": "loaded", "jobs_dataset": "present", "reason": None})
    data = client.get("/ready").json()["data"]
    assert data["status"] == expected
    assert data["checks"]["text_cleaning"]["matches_index"] is (mode == "nltk")
    if mode == "fallback":
        assert "nltk.downloader stopwords wordnet" in data["checks"]["text_cleaning"]["reason"]


def test_readiness_is_not_ready_just_because_files_exist():
    status = RetrievalService(probe=True).status(check=False)
    assert status["faiss"] == "not_checked"
    assert status["active_mode"] == "unknown"


# ------------------------------------------------------------------
# Scoring
# ------------------------------------------------------------------

@pytest.mark.parametrize("bad", [None, float("nan"), float("inf"), -float("inf"), "x"])
def test_score_components_are_always_finite(bad):
    assert bounded_component(bad) == 0.0
    score = calculate_final_ats_score(bad, 50, 50)
    assert math.isfinite(score) and 0 <= score <= 100


def test_scores_are_clamped():
    assert calculate_final_ats_score(150, 150, 150) == 100.0
    assert calculate_final_ats_score(-10, -10, -10) == 0.0


def test_ranking_ties_are_deterministic(recruiter_client, monkeypatch):
    monkeypatch.setattr(main.retrieval_service, "score_job_description_with_method", lambda r, j: (50.0, "tfidf"))
    same = "Skills: Python, Docker. Experience with Python projects and education."
    body = {"job_description": "Python and Docker developer", "candidates": [
        {"candidate_id": "zeta", "resume_text": same},
        {"candidate_id": "alpha", "resume_text": same},
    ]}
    first = recruiter_client.post("/rank_candidates", json=body).json()["data"]
    body["candidates"].reverse()
    second = recruiter_client.post("/rank_candidates", json=body).json()["data"]
    assert [c["candidate_id"] for c in first["candidates"]] == ["alpha", "zeta"]
    assert [c["candidate_id"] for c in second["candidates"]] == ["alpha", "zeta"]
    assert first["scoring_version"] == SCORING_VERSION
    assert first["semantic_method"] == "tfidf"


def test_analysis_reports_versions_and_sample_data_label(client, monkeypatch):
    monkeypatch.setattr(main.retrieval_service, "retrieve_jobs", lambda text, k=5: [{
        "job_title": "Django Developer", "job_description": "Django and Python", "cleaned_description": "",
        "semantic_score": 60.0, "index": 0, "retrieval_method": "tfidf"}])
    data = client.post("/analyze_resume", json={"resume_text": LONG_TEXT}).json()["data"]
    assert data["retrieval_method"] == "tfidf"
    assert data["semantic_method"] == "tfidf"
    assert data["scoring_version"] == SCORING_VERSION
    assert data["score_breakdown"]["scoring_version"] == SCORING_VERSION
    assert data["top_jobs"][0]["source"] == "sample_dataset"
    assert "not live vacancies" in data["job_data_note"]
    total = sum(c["contribution"] for c in data["score_breakdown"]["components"].values())
    assert total == pytest.approx(data["ats_score"], abs=0.02)


def test_job_description_skills_are_extracted_from_original_text(client, monkeypatch):
    monkeypatch.setattr(main.retrieval_service, "retrieve_jobs", lambda text, k=5: [])
    monkeypatch.setattr(main.retrieval_service, "score_job_description_with_method", lambda r, j: (40.0, "embedding"))
    data = client.post("/analyze_resume", json={
        "resume_text": "Skills: C#, .NET",
        "job_description": "Required: C#, .NET, Node.js and CI/CD.",
    }).json()["data"]
    assert set(data["matched_skills"]) == {"C#", ".NET"}
    assert set(data["missing_skills"]) == {"Node.js", "CI/CD"}


# ------------------------------------------------------------------
# Safe error responses and CORS
# ------------------------------------------------------------------

def test_validation_errors_do_not_echo_resume_text(recruiter_client, caplog):
    secret = "Jane Secret Candidate 555-0100"
    candidates = [{"candidate_id": str(i), "resume_text": secret} for i in range(51)]
    response = recruiter_client.post("/rank_candidates", json={"job_description": "x", "candidates": candidates})
    assert response.status_code == 422
    assert secret not in response.text
    assert response.json()["error_code"] == "validation_error"


def test_cors_rejects_unknown_origins(client):
    response = client.options("/analyze_resume", headers={
        "Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert response.headers.get("access-control-allow-origin") != "https://evil.example"
    allowed = settings.cors_origins[0]
    response = client.options("/analyze_resume", headers={
        "Origin": allowed, "Access-Control-Request-Method": "POST"})
    assert response.headers.get("access-control-allow-origin") == allowed
