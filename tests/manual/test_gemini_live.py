"""
Opt-in check against the REAL Gemini API (never part of the normal run).

    set RUN_GEMINI_LIVE=1 and GEMINI_API_KEY=<your key>, then
    python -m pytest tests/manual/test_gemini_live.py -q

It sends a short synthetic resume (no real person's data) and checks that
the response validates against the Coach and Roadmap schemas. Record the
result (date, model, pass/fail) in docs/ENGINEERING_LOG.md; until then the
real integration is UNVERIFIED.
"""

import os

import pytest

pytestmark = pytest.mark.skipif(
    not (os.getenv("RUN_GEMINI_LIVE") == "1" and os.getenv("GEMINI_API_KEY")),
    reason="Set RUN_GEMINI_LIVE=1 and GEMINI_API_KEY to run the real Gemini check",
)

SYNTHETIC_RESUME = """Test Candidate
SKILLS
Python, FastAPI, PostgreSQL, Docker
EXPERIENCE
Backend Developer, Example Co (2022 - 2024)
- Built REST APIs with FastAPI and PostgreSQL
- Containerised services with Docker
PROJECTS
- Inventory tracker: a FastAPI service with a React front end
"""


def test_live_coach_output_validates():
    from backend.services.feedback_service import FeedbackService
    result = FeedbackService().generate_feedback(SYNTHETIC_RESUME, ["Python", "FastAPI", "PostgreSQL", "Docker"],
                                                 "Backend Engineer", None, missing_skills=["Kubernetes", "AWS"])
    assert result["structured"]["sections"]
    assert result["feedback"]


def test_live_roadmap_output_validates():
    from backend.services.roadmap_service import RoadmapService
    result = RoadmapService().generate_roadmap(["Python", "FastAPI"], ["Kubernetes", "AWS"], "Backend Engineer",
                                               experience_level="intermediate")
    assert result["structured"]["steps"]
    assert "http" not in result["roadmap"]
