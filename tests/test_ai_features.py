"""
Phase 6: consent-gated Gemini features. The provider is always mocked
(tests/conftest.py::fake_gemini); tests/manual/test_gemini_live.py is the
opt-in real-provider check.
"""

import json

import pytest
import httpx
from google.genai.errors import APIError
from sqlalchemy import func, select

from backend.core.config import settings
from backend.db.models import Analysis, AuditEvent
from backend.db.session import SessionLocal
from backend.services.feedback_service import evidence_found, minimise_resume_text
from tests.test_persistence import RESUME_TEXT, SECRET_NAME, analyze, fake_retrieval, make_pdf, upload_resume  # noqa: F401

CONTACT_RESUME = (RESUME_TEXT + "\nContact: zora.candidate@example.com, +91 98765 43210, "
                  "https://linkedin.com/in/zora, github.com/zora\nEducation 2019 - 2023\n")


def grant(client, purpose):
    response = client.put(f"/consents/{purpose}", json={"granted": True, "policy_version": settings.consent_policy_version})
    assert response.status_code == 200, response.text


@pytest.fixture
def analysis(client):
    resume = upload_resume(client, make_pdf(CONTACT_RESUME))
    return analyze(client, resume["id"], job_title="Backend Engineer",
                   job_description="Python, FastAPI, Kubernetes and AWS")


# ------------------------------------------------------------------
# Consent enforcement (server side)
# ------------------------------------------------------------------

def test_provider_is_not_called_without_consent(client, analysis, fake_gemini):
    for path in ("/ai/resume_feedback", "/ai/career_roadmap"):
        response = client.post(path, json={"analysis_id": analysis["id"]})
        assert response.status_code == 403 and response.json()["error_code"] == "consent_required"
    assert fake_gemini.prompts == []


def test_withdrawal_blocks_future_requests_and_is_kept_in_history(client, analysis, fake_gemini):
    grant(client, "gemini_career_roadmap")
    assert client.post("/ai/career_roadmap", json={"analysis_id": analysis["id"]}).status_code == 200
    client.put("/consents/gemini_career_roadmap", json={"granted": False, "policy_version": settings.consent_policy_version})
    assert client.post("/ai/career_roadmap", json={"analysis_id": analysis["id"]}).status_code == 403
    assert len(fake_gemini.prompts) == 1
    history = client.get("/consents/history").json()["data"]
    assert [(h["purpose"], h["decision"]) for h in history] == [
        ("gemini_career_roadmap", "withdrawn"), ("gemini_career_roadmap", "granted")]
    assert all(h["policy_version"] == settings.consent_policy_version for h in history)


def test_consent_for_an_older_notice_must_be_renewed(client, analysis, fake_gemini, monkeypatch):
    grant(client, "gemini_resume_feedback")
    monkeypatch.setattr(settings, "consent_policy_version", "2099-01-01")  # the notice changed
    state = {c["purpose"]: c for c in client.get("/consents").json()["data"]}["gemini_resume_feedback"]
    assert state["granted"] is False and state["needs_review"] is True
    assert client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]}).status_code == 403
    assert fake_gemini.prompts == []


def test_consent_state_explains_what_is_sent(client):
    states = {c["purpose"]: c for c in client.get("/consents").json()["data"]}
    assert any("Resume text" in item for item in states["gemini_resume_feedback"]["data_sent"])
    assert any("resume text" in item.lower() for item in states["gemini_career_roadmap"]["data_not_sent"])


def test_recruiter_cannot_give_or_use_candidate_consent(recruiter_client):
    assert recruiter_client.get("/consents").status_code == 403
    assert recruiter_client.put("/consents/gemini_resume_feedback",
                                json={"granted": True, "policy_version": settings.consent_policy_version}).status_code == 403
    assert recruiter_client.post("/ai/resume_feedback", json={"analysis_id": "x"}).status_code == 403


# ------------------------------------------------------------------
# Data minimisation and structured output
# ------------------------------------------------------------------

def test_coach_sends_minimised_text_and_returns_validated_structure(client, analysis, fake_gemini):
    grant(client, "gemini_resume_feedback")
    response = client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]})
    assert response.status_code == 200, response.text
    prompt = fake_gemini.prompts[0]
    assert "zora.candidate@example.com" not in prompt and "98765" not in prompt and "linkedin.com" not in prompt
    assert "github.com/zora" not in prompt
    assert "2019 - 2023" in prompt            # dates are not mistaken for phone numbers
    assert "Never invent accomplishments" in prompt
    data = response.json()["data"]
    structured = data["structured"]
    assert structured["sections"][0]["title"] == "Skills presentation"
    evidence = {e["quote"]: e["verified"] for s in structured["sections"] for e in s["evidence"]}
    assert evidence == {"Python, FastAPI, Docker": True, "Increased revenue by 300%": False}  # invented quote flagged
    assert structured["unverified_evidence_count"] == 1
    assert data["model"] == settings.gemini_model and data["prompt_version"].startswith("coach-")


def test_roadmap_sends_no_resume_text_and_strips_links(client, analysis, fake_gemini):
    grant(client, "gemini_career_roadmap")
    response = client.post("/ai/career_roadmap", json={
        "analysis_id": analysis["id"], "experience_level": "beginner", "learning_goals": "Deploy services"})
    assert response.status_code == 200, response.text
    prompt = fake_gemini.prompts[0]
    assert SECRET_NAME not in prompt and "Delivered backend projects" not in prompt
    assert "Kubernetes" in prompt and "beginner" in prompt and "Deploy services" in prompt
    data = response.json()["data"]
    assert data["target_role"] == "Backend Engineer"
    step = data["structured"]["steps"][0]
    assert "https://" not in json.dumps(data)
    assert step["estimated_effort"] == "about 2 weeks part-time"
    assert step["already_in_resume"] is False


def test_generated_roadmap_and_checklist_progress_are_saved(client, other_client, analysis, fake_gemini):
    grant(client, "gemini_career_roadmap")
    response = client.post("/ai/career_roadmap", json={"analysis_id": analysis["id"]})
    assert response.status_code == 200, response.text
    saved = response.json()["data"]
    step = saved["structured"]["steps"][0]
    assert saved["id"] and step["milestone_id"]
    assert all(item["id"] for item in step["checklist_items"])
    assert saved["progress"]["percent"] == 0

    item = step["checklist_items"][0]
    updated = client.patch(
        f"/ai/career_roadmaps/{saved['id']}/checklist/{item['id']}",
        json={"completed": True},
    )
    assert updated.status_code == 200, updated.text
    data = updated.json()["data"]
    assert data["progress"]["completed_items"] == 1
    assert data["structured"]["steps"][0]["checklist_items"][0]["completed"] is True
    reopened = client.get(f"/ai/career_roadmaps/{saved['id']}")
    assert reopened.status_code == 200
    assert reopened.json()["data"]["progress"]["completed_items"] == 1
    assert other_client.get(f"/ai/career_roadmaps/{saved['id']}").status_code == 404


def test_generated_feedback_and_recommendation_progress_are_saved(client, other_client, analysis, fake_gemini):
    grant(client, "gemini_resume_feedback")
    response = client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]})
    assert response.status_code == 200, response.text
    saved = response.json()["data"]
    assert saved["id"] and saved["recommendation_items"]
    item = saved["recommendation_items"][0]
    updated = client.patch(
        f"/ai/resume_feedback/saved/{saved['id']}/recommendations/{item['id']}",
        json={"completed": True},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["data"]["progress"]["completed_items"] == 1
    assert client.get(f"/ai/resume_feedback/saved/{analysis['id']}").json()["data"]["id"] == saved["id"]
    assert other_client.get(f"/ai/resume_feedback/saved/{analysis['id']}").status_code == 404


def test_roadmap_uses_profile_target_role_by_default(client, fake_gemini):
    client.patch("/auth/me", json={"target_role": "Platform Engineer"})
    resume = upload_resume(client)
    sample = analyze(client, resume["id"])  # best sample-job match, no job title given
    grant(client, "gemini_career_roadmap")
    data = client.post("/ai/career_roadmap", json={"analysis_id": sample["id"]}).json()["data"]
    assert data["target_role"] == "Platform Engineer"


def test_roadmap_request_is_validated(client, analysis, fake_gemini):
    grant(client, "gemini_career_roadmap")
    response = client.post("/ai/career_roadmap", json={"analysis_id": analysis["id"], "experience_level": "guru"})
    assert response.status_code == 422
    assert fake_gemini.prompts == []


# ------------------------------------------------------------------
# Provider failures never break deterministic analysis
# ------------------------------------------------------------------

def test_call_provider_uses_configured_genai_client_and_timeout(monkeypatch):
    from types import SimpleNamespace
    from google import genai
    from backend.services import gemini_client
    from backend.services.feedback_service import CoachOutput

    captured = {}

    class FakeClient:
        def __init__(self, *, api_key, http_options):
            captured["api_key"] = api_key
            captured["timeout_ms"] = http_options.timeout
            self.models = self

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            captured["closed"] = True

        def generate_content(self, **kwargs):
            captured["request"] = kwargs
            return SimpleNamespace(text='{"ok": true}')

    monkeypatch.setattr(gemini_client, "api_key", lambda: "test-key-not-real")
    monkeypatch.setattr(genai, "Client", FakeClient)

    assert gemini_client.call_provider("synthetic test prompt", 2.5, CoachOutput) == '{"ok": true}'
    assert captured["api_key"] == "test-key-not-real"
    assert captured["timeout_ms"] == 2500
    assert captured["request"]["model"] == settings.gemini_model
    assert captured["request"]["contents"] == "synthetic test prompt"
    assert captured["request"]["config"].response_mime_type == "application/json"
    assert captured["request"]["config"].response_schema is CoachOutput
    assert captured["request"]["config"].max_output_tokens == 4096
    assert captured["request"]["config"].temperature == 0.3
    assert captured["closed"] is True


def test_roadmap_generation_gets_a_larger_output_budget_without_changing_coach(monkeypatch):
    from backend.services import gemini_client
    from backend.services.roadmap_service import RoadmapOutput
    from tests.conftest import ROADMAP_JSON

    budgets = []
    monkeypatch.setattr(settings, "gemini_api_key", "test-key-not-real")

    def provider(_prompt, _timeout, _schema=None, max_output_tokens=4096):
        budgets.append(max_output_tokens)
        return json.dumps(ROADMAP_JSON)

    monkeypatch.setattr(gemini_client, "call_provider", provider)
    gemini_client.generate_json("roadmap prompt", RoadmapOutput, "career_roadmap")
    gemini_client.generate_json("coach prompt", RoadmapOutput, "resume_feedback")
    assert budgets == [8192, 4096]


def test_invalid_structured_output_gets_one_bounded_correction(client, analysis, fake_gemini, monkeypatch):
    from tests.conftest import COACH_JSON
    from backend.services import gemini_client

    grant(client, "gemini_resume_feedback")
    responses = iter(["{invalid", json.dumps(COACH_JSON)])
    prompts = []
    monkeypatch.setattr(gemini_client, "call_provider",
                        lambda prompt, _timeout, _schema=None, **_kwargs:
                        (prompts.append(prompt), next(responses))[1])
    response = client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]})
    assert response.status_code == 200, response.text
    assert len(prompts) == 2
    assert "CORRECTION" in prompts[1]


def test_failed_feedback_regeneration_preserves_last_saved_result(client, analysis, fake_gemini):
    grant(client, "gemini_resume_feedback")
    first = client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]})
    assert first.status_code == 200
    saved_id = first.json()["data"]["id"]
    fake_gemini.text = "{}"
    failed = client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]})
    assert failed.status_code == 502
    assert failed.json()["error_code"] == "ai_output_invalid"
    history = client.get(f"/ai/resume_feedback/history?analysis_id={analysis['id']}")
    assert history.status_code == 200
    assert [entry["id"] for entry in history.json()["data"]] == [saved_id]
    after = client.get(f"/analyses/{analysis['id']}").json()["data"]
    assert after["result"]["ats_score"] == analysis["result"]["ats_score"]


def test_missing_python_module_name_is_logged_without_exception_message(client, analysis, fake_gemini, caplog,
                                                                        monkeypatch):
    import logging
    from backend.services import gemini_client

    grant(client, "gemini_resume_feedback")
    monkeypatch.setattr(gemini_client, "call_provider",
                        lambda *_args, **_kwargs: (_ for _ in ()).throw(ModuleNotFoundError(
                            "sensitive text must not be logged", name="google.genai")))
    with caplog.at_level(logging.WARNING, logger="talentsync"):
        response = client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]})
    assert response.status_code == 502
    assert "missing_module=google.genai" in caplog.text
    assert "sensitive text must not be logged" not in caplog.text

@pytest.mark.parametrize("error, status, code, attempts", [
    (APIError(429, {"error": {"message": "quota", "status": "RESOURCE_EXHAUSTED"}}),
     503, "ai_rate_limited", 1),                                    # no retry on quota
    (APIError(504, {"error": {"message": "slow", "status": "DEADLINE_EXCEEDED"}}),
     504, "ai_timeout", 2),                                         # one retry, then timeout
    (APIError(503, {"error": {"message": "down", "status": "UNAVAILABLE"}}),
     502, "ai_unavailable", 2),
    (httpx.ReadTimeout("slow"), 504, "ai_timeout", 2),
    (RuntimeError("boom"), 502, "ai_unavailable", 1),
])
def test_provider_errors_are_clear_and_leave_analysis_intact(client, analysis, fake_gemini, error, status, code, attempts):
    grant(client, "gemini_resume_feedback")
    fake_gemini.error = error
    response = client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]})
    assert response.status_code == status and response.json()["error_code"] == code
    assert len(fake_gemini.prompts) == attempts
    assert str(error) not in response.json()["message"]
    again = client.get(f"/analyses/{analysis['id']}").json()["data"]
    assert again["result"]["ats_score"] == analysis["result"]["ats_score"]
    assert client.post("/analyses", json={"resume_id": analysis["resume_id"]}).status_code == 201


@pytest.mark.parametrize("text", ["not json at all", json.dumps({"overall_summary": "x"}),
                                  json.dumps({"overall_summary": "x", "sections": [{"area": "astrology", "assessment": "y"}]})])
def test_malformed_model_output_is_rejected(client, analysis, fake_gemini, text):
    grant(client, "gemini_resume_feedback")
    fake_gemini.text = text
    response = client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]})
    assert response.status_code == 502 and response.json()["error_code"] == "ai_output_invalid"


def test_fenced_json_is_accepted(client, analysis, fake_gemini):
    from tests.conftest import COACH_JSON
    grant(client, "gemini_resume_feedback")
    fake_gemini.text = "```json\n" + json.dumps(COACH_JSON) + "\n```"
    assert client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]}).status_code == 200


def test_not_configured_is_reported_without_calling_anything(client, analysis, monkeypatch):
    from backend.services import gemini_client
    calls = []
    monkeypatch.setattr(settings, "gemini_api_key", None)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(gemini_client, "call_provider", lambda *a: calls.append(a))
    grant(client, "gemini_resume_feedback")
    response = client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]})
    assert response.status_code == 503 and response.json()["error_code"] == "ai_not_configured"
    assert calls == []


def test_ai_output_never_changes_stored_scores(client, analysis, fake_gemini):
    grant(client, "gemini_resume_feedback")
    with SessionLocal() as db:
        before = db.get(Analysis, analysis["id"]).result
    client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]})
    with SessionLocal() as db:
        assert db.get(Analysis, analysis["id"]).result == before


# ------------------------------------------------------------------
# Usage controls and logging
# ------------------------------------------------------------------

def test_daily_ai_limit(client, analysis, fake_gemini, monkeypatch):
    monkeypatch.setattr(settings, "ai_daily_limit_per_user", 2)
    grant(client, "gemini_resume_feedback")
    fake_gemini.error = APIError(503, {"error": {"message": "down", "status": "UNAVAILABLE"}})  # failed calls count too
    for _ in range(2):
        client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]})
    response = client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]})
    assert response.status_code == 429 and response.json()["error_code"] == "ai_daily_limit"
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(AuditEvent)
                         .where(AuditEvent.action == "gemini_feedback_requested")) == 2


def test_ai_logs_contain_no_resume_text_or_key(client, analysis, fake_gemini):
    from pathlib import Path
    log_file = Path(settings.log_path)
    before = log_file.read_text(encoding="utf-8") if log_file.exists() else ""
    grant(client, "gemini_resume_feedback")
    client.post("/ai/resume_feedback", json={"analysis_id": analysis["id"]})
    new = log_file.read_text(encoding="utf-8")[len(before):]
    assert "ai_call_ok purpose=resume_feedback" in new
    assert "Zorawar" not in new and "test-key-not-real" not in new and "Quantify results" not in new


# ------------------------------------------------------------------
# Unit helpers
# ------------------------------------------------------------------

def test_minimise_resume_text():
    text = minimise_resume_text("Jane, jane.doe@mail.co.uk, (+1) 415-555-0134, www.jane.dev\n2018 - 2022, 5 ml")
    assert "jane.doe" not in text and "555" not in text and "jane.dev" not in text
    assert "2018 - 2022" in text and "Jane" in text


@pytest.mark.parametrize("quote, found", [("built REST APIs with FastAPI", True), ("“Built REST APIs with FastAPI.”", True),
                                          ("Led a team of 40 engineers", False), ("", False)])
def test_evidence_check(quote, found):
    assert evidence_found(quote, "Built REST APIs with FastAPI and PostgreSQL;") is found
