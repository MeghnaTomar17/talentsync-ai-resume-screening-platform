"""
Phase 3: persisted resumes, versions, analyses and consent; ownership
isolation; deletion; transactions; migrations; no resume content in logs.
"""

import os
from pathlib import Path

import fitz
import pytest
from sqlalchemy import func, select

import backend.main as main
from backend.core.config import settings
from backend.db.models import Analysis, ConsentRecord, ExtractedSkill, Resume, ResumeVersion, User
from backend.db.session import SessionLocal
from backend.storage import LocalFileStorage
from tests.conftest import PASSWORD, ROOT, _client, register, run_migrations

SECRET_NAME = "Zorawar Unique-Candidate"
RESUME_TEXT = (
    f"{SECRET_NAME}\nSKILLS\nPython, FastAPI, Docker, PostgreSQL, C++\n"
    "EXPERIENCE\nBuilt REST APIs with FastAPI and PostgreSQL; deployed with Docker on AWS.\n"
    + "Delivered backend projects and education programs. " * 20
)


def make_pdf(text=RESUME_TEXT) -> bytes:
    doc = fitz.open()
    doc.new_page().insert_textbox(fitz.Rect(40, 40, 560, 800), text, fontsize=9)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture(autouse=True)
def fake_retrieval(monkeypatch):
    job = {"job_title": "Backend Developer", "job_description": "Python, FastAPI, Kubernetes and AWS",
           "cleaned_description": "", "semantic_score": 70.0, "index": 0, "retrieval_method": "faiss"}
    monkeypatch.setattr(main.retrieval_service, "retrieve_jobs", lambda text, k=5: [job])
    monkeypatch.setattr(main.retrieval_service, "score_job_description_with_method", lambda r, j: (60.0, "embedding"))


def upload_resume(client, content=None, name="My Resume.pdf"):
    response = client.post("/resumes?enable_ocr=false",
                           files={"file": (name, content or make_pdf(), "application/pdf")})
    assert response.status_code == 201, response.text
    return response.json()["data"]


def analyze(client, resume_id, **extra):
    response = client.post("/analyses", json={"resume_id": resume_id, **extra})
    assert response.status_code == 201, response.text
    return response.json()["data"]


def stored_files():
    root = Path(settings.storage_path) / "resumes"
    return sorted(p for p in root.rglob("*.pdf")) if root.exists() else []


# ------------------------------------------------------------------
# Resumes and versions
# ------------------------------------------------------------------

def test_upload_stores_resume_version_text_and_private_file(client):
    data = upload_resume(client, name="../../etc/Jane Doe CV.pdf")
    assert data["display_name"] == "Jane Doe CV.pdf"  # path stripped
    version = data["latest_version"]
    assert version["version_number"] == 1
    assert version["parse_status"] == "ok"
    assert len(version["content_hash"]) == 64
    files = stored_files()
    assert len(files) == 1
    assert "Jane" not in files[0].name and ".." not in str(files[0])

    detail = client.get(f"/resumes/{data['id']}/versions/1").json()["data"]
    assert SECRET_NAME in detail["extracted_text"]
    download = client.get(f"/resumes/{data['id']}/versions/1/file")
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/pdf"
    assert download.headers["content-disposition"].startswith("attachment")
    assert download.content.startswith(b"%PDF")


def test_new_version_keeps_old_analyses_unchanged(client):
    resume = upload_resume(client)
    first = analyze(client, resume["id"])
    response = client.post(f"/resumes/{resume['id']}/versions?enable_ocr=false",
                           files={"file": ("v2.pdf", make_pdf(RESUME_TEXT + "\nKubernetes"), "application/pdf")})
    assert response.status_code == 201
    assert response.json()["data"]["version_count"] == 2
    second = analyze(client, resume["id"])
    assert second["version_number"] == 2
    assert "Kubernetes" in second["result"]["extracted_skills"]
    again = client.get(f"/analyses/{first['id']}").json()["data"]
    assert again["version_number"] == 1
    assert again["result"] == first["result"]  # immutable history
    old = analyze(client, resume["id"], version_number=1)
    assert "Kubernetes" not in old["result"]["extracted_skills"]


def test_invalid_upload_stores_nothing(client):
    for content in (b"not a pdf", make_pdf("")):
        response = client.post("/resumes?enable_ocr=false", files={"file": ("x.pdf", content, "application/pdf")})
        assert response.status_code in (415, 422)
    assert client.get("/resumes").json()["data"] == []
    assert stored_files() == []
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Resume)) == 0


def test_storage_rejects_path_traversal_keys(tmp_path):
    storage = LocalFileStorage(tmp_path)
    for key in ("../secret.pdf", "..\\x.pdf", "abc.pdf", "/etc/passwd"):
        with pytest.raises(ValueError):
            storage.read(key)


# ------------------------------------------------------------------
# Analyses
# ------------------------------------------------------------------

def test_analysis_is_persisted_with_versions_and_skills(client):
    resume = upload_resume(client)
    data = analyze(client, resume["id"], job_title="Backend Engineer",
                   job_description="Python, FastAPI, Kubernetes, AWS and Docker")
    assert data["job_source"] == "provided"
    assert data["job_title"] == "Backend Engineer"
    assert data["scoring_version"] and data["extractor_version"] and data["vocabulary_version"]
    assert "C++" in data["result"]["extracted_skills"]
    assert data["result"]["semantic_method"] == "embedding"
    with SessionLocal() as db:
        stored = db.get(Analysis, data["id"])
        assert stored.ats_score == data["result"]["ats_score"]
        skills = db.scalars(select(ExtractedSkill.skill).where(ExtractedSkill.analysis_id == stored.id)).all()
        assert set(skills) == set(data["result"]["extracted_skills"])

    history = client.get("/analyses").json()["data"]
    assert [a["id"] for a in history] == [data["id"]]
    assert history[0]["resume_name"] == "My Resume.pdf"


def test_data_survives_sign_out_and_new_device(client):
    email = client.get("/auth/me").json()["data"]["email"]
    resume = upload_resume(client)
    analysis = analyze(client, resume["id"])
    client.post("/auth/logout")
    device = _client()
    device.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert [r["id"] for r in device.get("/resumes").json()["data"]] == [resume["id"]]
    assert device.get(f"/analyses/{analysis['id']}").json()["data"]["result"]["ats_score"] == analysis["result"]["ats_score"]


def test_failed_analysis_leaves_no_partial_records(client, monkeypatch):
    resume = upload_resume(client)

    def boom(*args, **kwargs):
        raise RuntimeError("simulated failure while saving skills")

    monkeypatch.setattr("backend.routers.analyses.ExtractedSkill", boom)
    from fastapi.testclient import TestClient
    from tests.conftest import CSRF
    safe = TestClient(main.app, headers=CSRF, raise_server_exceptions=False)
    safe.cookies = client.cookies
    response = safe.post("/analyses", json={"resume_id": resume["id"]})
    assert response.status_code == 500
    assert "simulated" not in response.text  # no internal details leaked
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Analysis)) == 0


# ------------------------------------------------------------------
# Ownership isolation (direct API calls with another user's ids)
# ------------------------------------------------------------------

def test_users_cannot_access_each_others_data(client, other_client):
    resume = upload_resume(client)
    analysis = analyze(client, resume["id"])
    rid, aid = resume["id"], analysis["id"]

    for path in (f"/resumes/{rid}", f"/resumes/{rid}/versions/1", f"/resumes/{rid}/versions/1/file",
                 f"/analyses/{aid}"):
        response = other_client.get(path)
        assert response.status_code == 404, path
    assert other_client.delete(f"/resumes/{rid}").status_code == 404
    assert other_client.delete(f"/analyses/{aid}").status_code == 404
    assert other_client.post("/analyses", json={"resume_id": rid}).status_code == 404
    assert other_client.post(f"/resumes/{rid}/versions",
                             files={"file": ("x.pdf", make_pdf(), "application/pdf")}).status_code == 404
    assert other_client.post("/ai/resume_feedback", json={"analysis_id": aid}).status_code == 404
    assert other_client.get("/resumes").json()["data"] == []
    assert other_client.get("/analyses").json()["data"] == []
    # still intact for the owner
    assert client.get(f"/analyses/{aid}").status_code == 200


def test_recruiter_cannot_read_candidate_resumes(client, recruiter_client):
    resume = upload_resume(client)
    assert recruiter_client.get(f"/resumes/{resume['id']}").status_code == 403


# ------------------------------------------------------------------
# Deletion
# ------------------------------------------------------------------

def test_deleting_a_resume_removes_versions_files_and_analyses(client):
    resume = upload_resume(client)
    analyze(client, resume["id"])
    assert len(stored_files()) == 1
    assert client.delete(f"/resumes/{resume['id']}").status_code == 200
    assert client.get(f"/resumes/{resume['id']}").status_code == 404
    assert client.get("/analyses").json()["data"] == []
    assert stored_files() == []
    with SessionLocal() as db:
        for model in (Resume, ResumeVersion, Analysis, ExtractedSkill):
            assert db.scalar(select(func.count()).select_from(model)) == 0


def test_deleting_an_analysis_keeps_the_resume(client):
    resume = upload_resume(client)
    analysis = analyze(client, resume["id"])
    assert client.delete(f"/analyses/{analysis['id']}").status_code == 200
    assert client.get(f"/analyses/{analysis['id']}").status_code == 404
    assert client.get(f"/resumes/{resume['id']}").status_code == 200


def test_account_deletion_removes_everything(client, other_client):
    upload_resume(other_client)  # someone else's data must survive
    resume = upload_resume(client)
    analyze(client, resume["id"])
    assert client.request("DELETE", "/auth/me", json={"password": "wrong password!!"}).status_code == 401
    assert client.request("DELETE", "/auth/me", json={"password": PASSWORD}).status_code == 200
    assert client.get("/auth/me").status_code == 401
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(User)) == 1
        assert db.scalar(select(func.count()).select_from(Resume)) == 1
        assert db.scalar(select(func.count()).select_from(Analysis)) == 0
    assert len(stored_files()) == 1


# ------------------------------------------------------------------
# Consent
# ------------------------------------------------------------------

def test_ai_features_never_call_gemini_without_consent(client, monkeypatch):
    calls = []
    monkeypatch.setattr("backend.services.feedback_service.generate_resume_feedback",
                        lambda *a: calls.append(a) or "# Suggestions\n- x")
    monkeypatch.setattr("backend.services.roadmap_service.generate_career_roadmap",
                        lambda *a: calls.append(a) or "- step")
    resume = upload_resume(client)
    analysis = analyze(client, resume["id"])

    for path, body in (("/ai/resume_feedback", {"analysis_id": analysis["id"]}),
                       ("/ai/career_roadmap", {"analysis_id": analysis["id"]}),
                       ("/resume_feedback", {"resume_text": "x", "resume_skills": []}),
                       ("/career_roadmap", {"resume_skills": [], "missing_skills": []})):
        response = client.post(path, json=body)
        assert response.status_code == 403, path
        assert response.json()["error_code"] == "consent_required"
    assert calls == []


def test_consent_grant_and_withdrawal_are_recorded(client, monkeypatch):
    calls = []
    monkeypatch.setattr("backend.services.feedback_service.generate_resume_feedback",
                        lambda *a: calls.append(a) or "# Suggestions\n- Quantify results")
    resume = upload_resume(client)
    analysis = analyze(client, resume["id"])
    policy = settings.consent_policy_version

    states = {c["purpose"]: c for c in client.get("/consents").json()["data"]}
    assert states["gemini_resume_feedback"]["granted"] is False

    stale = client.put("/consents/gemini_resume_feedback", json={"granted": True, "policy_version": "old"})
    assert stale.status_code == 400

    client.put("/consents/gemini_resume_feedback", json={"granted": True, "policy_version": policy})
    response = client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]})
    assert response.status_code == 200
    assert response.json()["data"]["suggestions"] == ["Quantify results"]
    assert len(calls) == 1
    assert SECRET_NAME in calls[0][0]  # resume text was sent only after consent

    client.put("/consents/gemini_resume_feedback", json={"granted": False, "policy_version": policy})
    assert client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]}).status_code == 403
    assert len(calls) == 1
    with SessionLocal() as db:
        decisions = db.scalars(select(ConsentRecord.decision).order_by(ConsentRecord.created_at)).all()
    assert decisions == ["granted", "withdrawn"]


def test_consent_is_per_purpose(client, monkeypatch):
    monkeypatch.setattr("backend.services.roadmap_service.generate_career_roadmap", lambda *a: "- Learn Kubernetes")
    resume = upload_resume(client)
    analysis = analyze(client, resume["id"])
    client.put("/consents/gemini_career_roadmap",
               json={"granted": True, "policy_version": settings.consent_policy_version})
    assert client.post("/ai/career_roadmap", json={"analysis_id": analysis["id"]}).status_code == 200
    assert client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]}).status_code == 403


# ------------------------------------------------------------------
# Logs, readiness and migrations
# ------------------------------------------------------------------

def test_logs_contain_no_resume_content_or_filenames(client):
    log_file = Path(settings.log_path)
    before = log_file.read_text(encoding="utf-8") if log_file.exists() else ""
    resume = upload_resume(client, name="Zorawar-Private-CV.pdf")
    analyze(client, resume["id"], job_description="Python and FastAPI")
    for handler in __import__("backend.core.logger", fromlist=["logger"]).logger.handlers:
        handler.flush()
    new_lines = log_file.read_text(encoding="utf-8")[len(before):]
    assert new_lines  # something was logged
    assert "Zorawar" not in new_lines
    assert PASSWORD not in new_lines


def test_readiness_reports_database_and_migration_state(client):
    checks = client.get("/ready").json()["data"]["checks"]
    assert checks["database"]["status"] == "ok"
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    head = ScriptDirectory.from_config(Config(str(ROOT / "alembic.ini"))).get_current_head()
    assert checks["database"]["revision"] == head


def test_upgrade_from_previous_schema_keeps_existing_rows(tmp_path):
    """Upgrading a database created at revision 0001 keeps its users (spec 9.4)."""
    from sqlalchemy import create_engine, text
    url = f"sqlite:///{tmp_path / 'upgrade.db'}"
    run_migrations(url, "0001")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text(
            "INSERT INTO users (id, email, password_hash, role, display_name, status, created_at, updated_at) "
            "VALUES ('u1', 'old@example.com', 'x', 'candidate', 'Old User', 'active', '2026-11-12', '2026-11-12')"))
    run_migrations(url)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT email FROM users")).scalars().all() == ["old@example.com"]


def test_migrations_downgrade_and_upgrade_cleanly(tmp_path):
    url = f"sqlite:///{tmp_path / 'migrate.db'}"
    run_migrations(url)
    run_migrations(url, "base", downgrade=True)
    run_migrations(url)
    from sqlalchemy import create_engine, inspect
    tables = set(inspect(create_engine(url)).get_table_names())
    assert {"users", "user_sessions", "resumes", "resume_versions", "analyses", "extracted_skills",
            "consent_records", "audit_events", "alembic_version", "jobs", "screening_batches",
            "screening_candidates"} <= tables


def test_models_match_the_migrations():
    """Autogenerate finds no difference between ORM models and the migrated schema."""
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from backend.db.session import Base, engine
    with engine.connect() as connection:
        diff = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    assert diff == []
