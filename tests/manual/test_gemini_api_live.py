"""Opt-in real-provider checks through the candidate HTTP API endpoints.

These use the test suite's temporary SQLite database and synthetic resume data.
Set RUN_GEMINI_LIVE=1 and GEMINI_API_KEY to enable; never use real candidate data.
"""

import os

import pytest

from backend.core.config import settings
from tests.conftest import PASSWORD, register
from tests.test_persistence import RESUME_TEXT, analyze, make_pdf, upload_resume

pytestmark = pytest.mark.skipif(
    not (os.getenv("RUN_GEMINI_LIVE") == "1" and os.getenv("GEMINI_API_KEY")),
    reason="Set RUN_GEMINI_LIVE=1 and GEMINI_API_KEY to run the real Gemini check",
)


@pytest.fixture
def live_candidate(client):
    """Create only synthetic test records in the isolated SQLite test database."""
    register(client, "candidate", password=PASSWORD, name="Synthetic Gemini Test")
    resume = upload_resume(client, make_pdf(RESUME_TEXT))
    analysis_result = analyze(
        client, resume["id"], job_title="Backend Engineer",
        job_description="Python, FastAPI, PostgreSQL, Kubernetes and AWS",
    )
    return analysis_result


def _grant(client, purpose):
    response = client.put(
        f"/consents/{purpose}",
        json={"granted": True, "policy_version": settings.consent_policy_version},
    )
    assert response.status_code == 200, response.text


def test_live_resume_feedback_api_endpoint(client, live_candidate):
    _grant(client, "gemini_resume_feedback")
    response = client.post("/ai/resume_feedback", json={"analysis_id": live_candidate["id"]})
    assert response.status_code == 200, response.text
    body = response.json()["data"]
    assert body["structured"]["sections"]
    assert body["feedback"]


def test_live_career_roadmap_api_endpoint(client, live_candidate):
    _grant(client, "gemini_career_roadmap")
    response = client.post("/ai/career_roadmap", json={"analysis_id": live_candidate["id"]})
    assert response.status_code == 200, response.text
    body = response.json()["data"]
    assert body["structured"]["steps"]
    assert "http" not in body["roadmap"].lower()
