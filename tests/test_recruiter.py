"""
Phase 5: recruiter jobs, batch screening, ranking, comparison, analytics,
export and recruiter-to-recruiter isolation.
"""

import csv
import io
from pathlib import Path

import pytest
from sqlalchemy import func, select

import backend.main as main
from backend.core.config import settings
from backend.db.models import AuditEvent, ScreeningCandidate
from backend.db.session import SessionLocal
from tests.conftest import _client, register
from tests.test_persistence import make_pdf

JD = """Backend Engineer
Requirements:
- 3+ years of experience building APIs
- Python, FastAPI and PostgreSQL
Nice to have:
- Kubernetes
"""


def resume(name, skills):
    return make_pdf(f"{name}\nSKILLS\n{skills}\nEXPERIENCE\nBuilt services with {skills}.\n"
                    + "Delivered backend projects for customers. " * 20)


@pytest.fixture(autouse=True)
def fake_semantic(monkeypatch):
    # Deterministic semantic score: the embedding model is not needed for these tests
    monkeypatch.setattr(main.retrieval_service, "score_job_description_with_method", lambda r, j: (50.0, "embedding"))


def create_job(client, **extra):
    body = {"title": "Backend Engineer", "description": JD, "required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "preferred_skills": ["Kubernetes"], "status": "open", **extra}
    response = client.post("/jobs", json=body)
    assert response.status_code == 201, response.text
    return response.json()["data"]


def upload(client, job_id, files):
    response = client.post(f"/jobs/{job_id}/candidates?enable_ocr=false",
                           files=[("files", (name, content, "application/pdf")) for name, content in files])
    assert response.status_code == 201, response.text
    return response.json()["data"]


def stored_files():
    root = Path(settings.storage_path) / "resumes"
    return sorted(root.rglob("*.pdf")) if root.exists() else []


# ------------------------------------------------------------------
# Jobs
# ------------------------------------------------------------------

def test_parse_job_description_suggests_separate_required_and_preferred(recruiter_client):
    response = recruiter_client.post("/jobs/parse", json={"title": "Senior Backend Engineer", "description": JD})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert {"Python", "FastAPI", "PostgreSQL"} <= set(data["required_skills"])
    assert data["preferred_skills"] == ["Kubernetes"]
    assert data["min_experience_years"] == 3 and data["max_experience_years"] is None
    assert data["role_level"] == "senior"
    assert data["parser_version"].startswith("jd-parser")


def test_parse_without_sections_says_so_and_invents_no_experience(recruiter_client):
    data = recruiter_client.post("/jobs/parse", json={"description": "We use React and TypeScript daily."}).json()["data"]
    assert data["preferred_skills"] == []
    assert data["min_experience_years"] is None
    assert any("headings" in note for note in data["notes"])


def test_job_lifecycle_create_edit_publish_pause_close(recruiter_client):
    job = create_job(recruiter_client, status="draft")
    assert job["status"] == "draft" and job["requirements_version"] == 1
    edited = recruiter_client.patch(f"/jobs/{job['id']}", json={"location": "Pune", "work_mode": "hybrid"}).json()["data"]
    assert edited["location"] == "Pune" and edited["requirements_version"] == 1  # not a scoring change
    edited = recruiter_client.patch(f"/jobs/{job['id']}", json={"required_skills": ["Python", "Django"]}).json()["data"]
    assert edited["requirements_version"] == 2
    for status in ("open", "paused", "closed"):
        data = recruiter_client.post(f"/jobs/{job['id']}/status", json={"status": status}).json()["data"]
        assert data["status"] == status
    assert data["closed_at"]
    assert recruiter_client.patch(f"/jobs/{job['id']}", json={"title": "New"}).json()["error_code"] == "job_closed"
    with SessionLocal() as db:
        changes = db.scalars(select(AuditEvent.details).where(AuditEvent.action == "job_status_changed")).all()
    assert [c["status"] for c in changes] == ["open", "paused", "closed"]


@pytest.mark.parametrize("body, code", [
    ({"title": " ", "description": "x"}, "validation_error"),
    ({"title": "Data Engineer", "description": "  "}, "job_requirements_missing"),
    ({"title": "Data Engineer", "description": "x", "min_experience_years": 5, "max_experience_years": 2},
     "invalid_experience_range"),
    ({"title": "Data Engineer", "required_skills": ["SQL"], "preferred_skills": ["sql"]}, "skill_required_and_preferred"),
    ({"title": "Data Engineer", "description": "x", "work_mode": "moon"}, "validation_error"),
])
def test_invalid_jobs_are_rejected(recruiter_client, body, code):
    response = recruiter_client.post("/jobs", json=body)
    assert response.json()["error_code"] == code, response.text


def test_candidates_cannot_use_recruiter_routes(client):
    assert client.post("/jobs", json={"title": "x", "description": "y"}).status_code == 403
    assert client.get("/jobs").status_code == 403
    assert client.get("/screenings").status_code == 403


# ------------------------------------------------------------------
# Batch screening
# ------------------------------------------------------------------

def test_batch_upload_handles_each_file_independently(recruiter_client):
    job = create_job(recruiter_client)
    strong = resume("Asha", "Python, FastAPI, PostgreSQL, Kubernetes")
    data = upload(recruiter_client, job["id"], [
        ("asha.pdf", strong),
        ("fake.pdf", b"this is not a pdf"),
        ("blank.pdf", make_pdf("")),
        ("asha-again.pdf", strong),
        ("ben.pdf", resume("Ben", "Java, Spring Boot")),
    ])
    statuses = {f["label"]: (f["status"], f["error_code"]) for f in data["files"]}
    assert statuses == {
        "asha.pdf": ("parsed", None), "fake.pdf": ("failed", "not_a_pdf"), "blank.pdf": ("failed", "pdf_no_text"),
        "asha-again.pdf": ("duplicate", None), "ben.pdf": ("parsed", None),
    }
    batch = data["batch"]
    assert (batch["file_count"], batch["parsed_count"], batch["failed_count"], batch["duplicate_count"]) == (5, 2, 2, 1)
    assert batch["status"] == "completed_with_errors"
    assert len(stored_files()) == 2  # only parsed files are kept

    ranking = recruiter_client.get(f"/jobs/{job['id']}/candidates").json()["data"]
    labels = [(c["rank"], c["label"], c["parse_status"]) for c in ranking["candidates"]]
    assert labels[:2] == [(1, "asha.pdf", "parsed"), (2, "ben.pdf", "parsed")]
    assert {(r, s) for r, _, s in labels[2:]} == {(None, "failed")}  # failed files listed, unranked
    top = ranking["candidates"][0]
    assert set(top["matched_skills"]) == {"Python", "FastAPI", "PostgreSQL"}
    assert top["preferred_matched"] == ["Kubernetes"]
    assert top["skill_overlap_score"] == 100
    assert ranking["tie_break"].startswith("ats_score desc")


def test_preferred_skills_do_not_change_the_score(recruiter_client):
    job = create_job(recruiter_client)
    upload(recruiter_client, job["id"], [("a.pdf", resume("A", "Python, FastAPI, PostgreSQL, Kubernetes")),
                                         ("b.pdf", resume("B", "Python, FastAPI, PostgreSQL"))])
    rows = {c["label"]: c for c in recruiter_client.get(f"/jobs/{job['id']}/candidates").json()["data"]["candidates"]}
    assert rows["a.pdf"]["skill_overlap_score"] == rows["b.pdf"]["skill_overlap_score"] == 100
    assert rows["b.pdf"]["preferred_missing"] == ["Kubernetes"]


def test_ranking_is_reproducible_and_matches_single_analysis_formula(recruiter_client):
    job = create_job(recruiter_client)
    files = [(f"c{i}.pdf", resume(f"C{i}", s)) for i, s in enumerate(["Python", "Python, FastAPI", "Go, Rust"])]
    upload(recruiter_client, job["id"], files)
    first = recruiter_client.get(f"/jobs/{job['id']}/candidates").json()["data"]["candidates"]
    rescored = recruiter_client.post(f"/jobs/{job['id']}/rescore").json()["data"]["candidates"]
    assert [(c["label"], c["ats_score"]) for c in first] == [(c["label"], c["ats_score"]) for c in rescored]
    from matching.ats_scorer import calculate_final_ats_score
    for c in first:
        assert c["ats_score"] == calculate_final_ats_score(c["semantic_score"], c["skill_overlap_score"], c["quality_score"])


def test_requirement_change_marks_scores_stale_until_rescored(recruiter_client):
    job = create_job(recruiter_client)
    upload(recruiter_client, job["id"], [("a.pdf", resume("A", "Python, Django"))])
    recruiter_client.patch(f"/jobs/{job['id']}", json={"required_skills": ["Python", "Django"]})
    assert recruiter_client.get(f"/jobs/{job['id']}").json()["data"]["stale_count"] == 1
    row = recruiter_client.get(f"/jobs/{job['id']}/candidates").json()["data"]["candidates"][0]
    assert row["stale"] and row["skill_overlap_score"] < 100  # unchanged until re-scored
    row = recruiter_client.post(f"/jobs/{job['id']}/rescore").json()["data"]["candidates"][0]
    assert not row["stale"] and row["skill_overlap_score"] == 100


def test_failed_file_can_be_retried_with_a_new_upload(recruiter_client):
    job = create_job(recruiter_client)
    failed = upload(recruiter_client, job["id"], [("scan.pdf", make_pdf(""))])["files"][0]
    assert failed["status"] == "failed"
    response = recruiter_client.post(f"/jobs/{job['id']}/candidates/{failed['candidate_id']}/retry?enable_ocr=false",
                                     files={"file": ("text.pdf", resume("Cara", "Python"), "application/pdf")})
    assert response.status_code == 200, response.text
    assert response.json()["data"]["status"] == "parsed"
    rows = recruiter_client.get(f"/jobs/{job['id']}/candidates").json()["data"]["candidates"]
    assert [(r["id"], r["label"], r["rank"]) for r in rows] == [(failed["candidate_id"], "text.pdf", 1)]
    again = recruiter_client.post(f"/jobs/{job['id']}/candidates/{failed['candidate_id']}/retry",
                                  files={"file": ("x.pdf", resume("D", "Go"), "application/pdf")})
    assert again.json()["error_code"] == "candidate_not_failed"


def test_batch_limits(recruiter_client, monkeypatch):
    job = create_job(recruiter_client)
    monkeypatch.setattr(settings, "max_batch_files", 2)
    response = recruiter_client.post(f"/jobs/{job['id']}/candidates",
                                     files=[("files", (f"{i}.pdf", b"x", "application/pdf")) for i in range(3)])
    assert response.json()["error_code"] == "batch_too_large"
    monkeypatch.setattr(settings, "max_batch_files", 20)
    monkeypatch.setattr(settings, "max_job_candidates", 1)
    response = recruiter_client.post(f"/jobs/{job['id']}/candidates",
                                     files=[("files", (f"{i}.pdf", b"x", "application/pdf")) for i in range(2)])
    assert response.json()["error_code"] == "job_candidate_limit"


def test_closed_job_accepts_no_uploads(recruiter_client):
    job = create_job(recruiter_client)
    recruiter_client.post(f"/jobs/{job['id']}/status", json={"status": "closed"})
    response = recruiter_client.post(f"/jobs/{job['id']}/candidates",
                                     files=[("files", ("a.pdf", resume("A", "Python"), "application/pdf"))])
    assert response.status_code == 409 and response.json()["error_code"] == "job_closed"


# ------------------------------------------------------------------
# Detail, comparison, analytics, export
# ------------------------------------------------------------------

def test_candidate_detail_comparison_and_analytics(recruiter_client):
    job = create_job(recruiter_client)
    data = upload(recruiter_client, job["id"], [
        ("a.pdf", resume("A", "Python, FastAPI, PostgreSQL")), ("b.pdf", resume("B", "Python, Flask")),
        ("bad.pdf", b"nope"),
    ])
    ids = {f["label"]: f["candidate_id"] for f in data["files"]}

    detail = recruiter_client.get(f"/jobs/{job['id']}/candidates/{ids['a.pdf']}").json()["data"]
    assert detail["rank"] == 1 and "SKILLS" in detail["extracted_text"]
    assert detail["result"]["score_breakdown"]["components"]

    cmp = recruiter_client.get(f"/jobs/{job['id']}/compare", params={"ids": f"{ids['a.pdf']},{ids['b.pdf']}"})
    assert cmp.status_code == 200, cmp.text
    cmp = cmp.json()["data"]
    assert cmp["required_coverage"]["FastAPI"] == {ids["a.pdf"]: "matched", ids["b.pdf"]: "partial"}  # Flask is related
    assert cmp["required_coverage"]["PostgreSQL"][ids["b.pdf"]] == "missing"
    assert cmp["preferred_coverage"]["Kubernetes"][ids["a.pdf"]] == "missing"
    assert recruiter_client.get(f"/jobs/{job['id']}/compare", params={"ids": ids["a.pdf"]}).json()["error_code"] == "invalid_comparison_size"
    assert recruiter_client.get(f"/jobs/{job['id']}/compare",
                                params={"ids": f"{ids['a.pdf']},{ids['bad.pdf']}"}).json()["error_code"] == "candidate_not_parsed"

    stats = recruiter_client.get(f"/jobs/{job['id']}/analytics").json()["data"]
    assert (stats["candidates_total"], stats["parsed"], stats["failed"]) == (3, 2, 1)
    assert sum(b["count"] for b in stats["score_distribution"]) == 2
    coverage = {s["skill"]: s for s in stats["required_skill_coverage"]}
    assert coverage["Python"]["count"] == 2 and coverage["Python"]["share"] == 1.0
    assert coverage["PostgreSQL"]["count"] == 1
    assert stats["failure_reasons"] == {"not_a_pdf": 1}
    assert "small sample" in stats["sample_size_note"]


def test_analytics_distinguish_unavailable_from_zero(recruiter_client):
    job = create_job(recruiter_client)
    stats = recruiter_client.get(f"/jobs/{job['id']}/analytics").json()["data"]
    assert stats["parsed"] == 0 and stats["average_ats_score"] is None and stats["median_ats_score"] is None


def test_csv_export_is_safe_and_recorded(recruiter_client):
    job = create_job(recruiter_client)
    upload(recruiter_client, job["id"], [("=HYPERLINK(evil).pdf", resume("Eve", "Python"))])
    response = recruiter_client.get(f"/jobs/{job['id']}/export.csv")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    text = response.content.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0][0].startswith("TalentSync screening export: Backend Engineer")
    header = rows.index(["rank", "candidate", "parse_status", "ats_score", "semantic_score", "skill_overlap_score",
                         "quality_score", "matched_required", "missing_required", "partial_required",
                         "preferred_matched", "warnings", "error", "stale"])
    assert rows[header + 1][1] == "'=HYPERLINK(evil).pdf"  # formula neutralised
    assert "Column definitions" in text
    assert "SKILLS" not in text and "Delivered backend projects" not in text  # no resume text
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(AuditEvent).where(AuditEvent.action == "screening_exported")) == 1


def test_remove_candidate_and_delete_job_remove_files(recruiter_client):
    job = create_job(recruiter_client)
    data = upload(recruiter_client, job["id"], [("a.pdf", resume("A", "Python")), ("b.pdf", resume("B", "Go"))])
    assert len(stored_files()) == 2
    recruiter_client.delete(f"/jobs/{job['id']}/candidates/{data['files'][0]['candidate_id']}")
    assert len(stored_files()) == 1
    assert recruiter_client.delete(f"/jobs/{job['id']}").status_code == 200
    assert stored_files() == []
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(ScreeningCandidate)) == 0


def test_screening_history_lists_batches(recruiter_client):
    job = create_job(recruiter_client)
    upload(recruiter_client, job["id"], [("a.pdf", resume("A", "Python"))])
    history = recruiter_client.get("/screenings").json()["data"]
    assert len(history) == 1 and history[0]["job_title"] == "Backend Engineer" and history[0]["parsed_count"] == 1


# ------------------------------------------------------------------
# Isolation and deletion
# ------------------------------------------------------------------

def test_recruiters_cannot_access_each_others_jobs(recruiter_client):
    job = create_job(recruiter_client)
    data = upload(recruiter_client, job["id"], [("a.pdf", resume("A", "Python")), ("b.pdf", resume("B", "Go"))])
    cid, cid2 = data["files"][0]["candidate_id"], data["files"][1]["candidate_id"]
    other = _client()
    register(other, "recruiter")
    jid = job["id"]
    for method, path in [("get", f"/jobs/{jid}"), ("get", f"/jobs/{jid}/candidates"),
                         ("get", f"/jobs/{jid}/candidates/{cid}"), ("get", f"/jobs/{jid}/analytics"),
                         ("get", f"/jobs/{jid}/export.csv"), ("get", f"/jobs/{jid}/compare?ids={cid},{cid2}"),
                         ("post", f"/jobs/{jid}/rescore"), ("delete", f"/jobs/{jid}/candidates/{cid}"),
                         ("delete", f"/jobs/{jid}")]:
        assert getattr(other, method)(path).status_code == 404, path
    assert other.patch(f"/jobs/{jid}", json={"title": "Hijack"}).status_code == 404
    assert other.post(f"/jobs/{jid}/status", json={"status": "closed"}).status_code == 404
    assert other.post(f"/jobs/{jid}/candidates", files=[("files", ("x.pdf", resume("X", "Go"), "application/pdf"))]).status_code == 404
    assert other.get("/jobs").json()["data"] == [] and other.get("/screenings").json()["data"] == []
    # A candidate id from one job cannot be read through another job of the same recruiter either
    second = create_job(recruiter_client, title="Another job")
    assert recruiter_client.get(f"/jobs/{second['id']}/candidates/{cid}").status_code == 404
    # still intact for the owner
    assert recruiter_client.get(f"/jobs/{jid}").json()["data"]["status"] == "open"


def test_recruiter_account_deletion_removes_jobs_and_files(recruiter_client):
    from tests.conftest import PASSWORD
    job = create_job(recruiter_client)
    upload(recruiter_client, job["id"], [("a.pdf", resume("A", "Python"))])
    response = recruiter_client.request("DELETE", "/auth/me", json={"password": PASSWORD})
    assert response.status_code == 200
    assert stored_files() == []
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(ScreeningCandidate)) == 0


def test_recruiter_export_includes_jobs_without_resume_text(recruiter_client):
    job = create_job(recruiter_client)
    upload(recruiter_client, job["id"], [("a.pdf", resume("Asha Secretname", "Python"))])
    text = recruiter_client.get("/auth/me/export").text
    assert "Backend Engineer" in text and "a.pdf" in text
    assert "Secretname" not in text
