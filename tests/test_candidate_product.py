"""
Phase 4: candidate product completion — profile, password change, data
export, resume rename, analysis comparison and explainable job
recommendations. Ownership is checked for every new endpoint.
"""

import json

from tests.conftest import PASSWORD, _client
from tests.test_persistence import RESUME_TEXT, SECRET_NAME, analyze, fake_retrieval, make_pdf, upload_resume  # noqa: F401


# ------------------------------------------------------------------
# Profile and password
# ------------------------------------------------------------------

def test_candidate_updates_profile_and_target_role(client):
    response = client.patch("/auth/me", json={"display_name": "  Asha Rao  ", "target_role": "Backend Engineer"})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["display_name"] == "Asha Rao"
    assert data["target_role"] == "Backend Engineer"
    assert client.get("/auth/me").json()["data"]["target_role"] == "Backend Engineer"
    # "" clears the optional field
    assert client.patch("/auth/me", json={"target_role": ""}).json()["data"]["target_role"] is None


def test_profile_fields_are_role_specific(client, recruiter_client):
    assert client.patch("/auth/me", json={"organization": "Acme"}).json()["error_code"] == "field_not_allowed"
    assert recruiter_client.patch("/auth/me", json={"target_role": "x"}).json()["error_code"] == "field_not_allowed"
    assert recruiter_client.patch("/auth/me", json={"organization": "Acme Hiring"}).json()["data"]["organization"] == "Acme Hiring"
    assert client.patch("/auth/me", json={"display_name": " "}).status_code == 422


def test_profile_requires_sign_in(anon_client):
    assert anon_client.patch("/auth/me", json={"display_name": "Nobody"}).status_code == 401


def test_password_change_signs_out_other_devices_only(client):
    email = client.get("/auth/me").json()["data"]["email"]
    other_device = _client()
    other_device.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert other_device.get("/auth/me").status_code == 200

    wrong = client.post("/auth/password", json={"current_password": "wrong password!", "new_password": "a brand new passphrase"})
    assert wrong.status_code == 401
    ok = client.post("/auth/password", json={"current_password": PASSWORD, "new_password": "a brand new passphrase"})
    assert ok.status_code == 200, ok.text

    assert client.get("/auth/me").status_code == 200           # this session stays
    assert other_device.get("/auth/me").status_code == 401     # other device signed out
    fresh = _client()
    assert fresh.post("/auth/login", json={"email": email, "password": PASSWORD}).status_code == 401
    assert fresh.post("/auth/login", json={"email": email, "password": "a brand new passphrase"}).status_code == 200


def test_password_change_rejects_weak_password(client):
    response = client.post("/auth/password", json={"current_password": PASSWORD, "new_password": "aaaaaaaaaaaa"})
    assert response.json()["error_code"] == "weak_password"


# ------------------------------------------------------------------
# Data export
# ------------------------------------------------------------------

def test_export_contains_only_own_data(client, other_client):
    resume = upload_resume(client)
    analyze(client, resume["id"])
    upload_resume(other_client, make_pdf("Someone Else\nSKILLS\nJava, Spring Boot\n" + "Projects and work. " * 30))

    response = client.get("/auth/me/export")
    assert response.status_code == 200
    assert response.headers["content-disposition"].startswith("attachment")
    data = json.loads(response.content)
    assert [r["id"] for r in data["resumes"]] == [resume["id"]]
    assert SECRET_NAME in data["resumes"][0]["versions"][0]["extracted_text"]
    assert len(data["analyses"]) == 1
    assert "Someone Else" not in response.text
    assert "password_hash" not in response.text


# ------------------------------------------------------------------
# Resume library
# ------------------------------------------------------------------

def test_rename_resume_keeps_versions_and_is_owner_only(client, other_client):
    resume = upload_resume(client)
    analysis = analyze(client, resume["id"])
    response = client.patch(f"/resumes/{resume['id']}", json={"display_name": "../Backend CV 2026.pdf"})
    assert response.status_code == 200
    assert response.json()["data"]["display_name"] == "Backend CV 2026.pdf"
    assert response.json()["data"]["version_count"] == 1
    assert client.get(f"/analyses/{analysis['id']}").json()["data"]["resume_name"] == "Backend CV 2026.pdf"
    assert other_client.patch(f"/resumes/{resume['id']}", json={"display_name": "x"}).status_code == 404


# ------------------------------------------------------------------
# Analysis comparison
# ------------------------------------------------------------------

def test_compare_two_versions_against_the_same_job(client):
    resume = upload_resume(client)
    jd = {"job_title": "Backend Engineer", "job_description": "Python, FastAPI, Kubernetes, AWS and Docker"}
    first = analyze(client, resume["id"], **jd)
    client.post(f"/resumes/{resume['id']}/versions?enable_ocr=false",
                files={"file": ("v2.pdf", make_pdf(RESUME_TEXT + "\nKubernetes"), "application/pdf")})
    second = analyze(client, resume["id"], **jd)

    response = client.get("/analyses/compare", params={"first": second["id"], "second": first["id"]})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["first"]["id"] == first["id"]   # ordered oldest first
    assert data["second"]["version_number"] == 2
    assert data["skills_added"] == ["Kubernetes"]
    assert data["skills_removed"] == []
    assert data["same_job"] and data["comparable"]
    assert "Kubernetes" in data["missing_skills_first"] and "Kubernetes" not in data["missing_skills_second"]
    ats = data["scores"]["ats_score"]
    assert ats["change"] == round(ats["second"] - ats["first"], 2)


def test_compare_warns_about_different_jobs(client):
    resume = upload_resume(client)
    first = analyze(client, resume["id"])
    second = analyze(client, resume["id"], job_title="Data Engineer", job_description="Spark, Airflow and SQL")
    data = client.get("/analyses/compare", params={"first": first["id"], "second": second["id"]}).json()["data"]
    assert data["same_job"] is False and data["comparable"] is False
    assert any("different jobs" in w for w in data["warnings"])


def test_compare_is_owner_only_and_validates_input(client, other_client, recruiter_client):
    resume = upload_resume(client)
    a = analyze(client, resume["id"])
    b = analyze(client, resume["id"])
    assert client.get("/analyses/compare", params={"first": a["id"], "second": a["id"]}).json()["error_code"] == "same_analysis"
    assert other_client.get("/analyses/compare", params={"first": a["id"], "second": b["id"]}).status_code == 404
    assert recruiter_client.get("/analyses/compare", params={"first": a["id"], "second": b["id"]}).status_code == 403


# ------------------------------------------------------------------
# Job recommendations
# ------------------------------------------------------------------

def test_recommendations_explain_matched_and_missing_skills(client):
    resume = upload_resume(client)
    result = analyze(client, resume["id"])["result"]
    job = result["top_jobs"][0]
    assert job["source"] == "sample_dataset"
    assert set(job["matched_skills"]) >= {"Python", "FastAPI"}
    assert "Kubernetes" in job["missing_skills"]
    assert "skills detected in this job" in job["match_explanation"]
    assert "semantic similarity" in job["match_explanation"]
    assert result["job_data_note"]  # labelled as sample data, not live vacancies
