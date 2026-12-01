import os
import sys
import tempfile
import uuid
from pathlib import Path

import pytest

# Make the repository root importable (preprocessing/, pdf_parser/, ...)
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Keep test logs, uploads, stored files and the database out of the project folder
_TMP = Path(tempfile.gettempdir()) / f"talentsync-tests-{os.getpid()}"
os.environ.setdefault("LOG_DIR", str(_TMP / "logs"))
os.environ.setdefault("UPLOAD_DIR", str(_TMP / "uploads"))
os.environ.setdefault("STORAGE_DIR", str(_TMP / "storage"))
# Tests run against SQLite by default; set TEST_DATABASE_URL to a dedicated
# PostgreSQL database to run the same suite on PostgreSQL. All data in that
# database is deleted between tests.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_TMP / 'test.db'}")
# The FAISS probe runs in its own tests; elsewhere it would only slow the suite down
os.environ.setdefault("FAISS_STARTUP_PROBE", "false")
_TMP.mkdir(parents=True, exist_ok=True)

CSRF = {"X-Requested-With": "XMLHttpRequest"}
PASSWORD = "correct horse battery staple"


def run_migrations(url: str, revision: str = "head", downgrade: bool = False) -> None:
    from alembic import command
    from alembic.config import Config
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.attributes["url"] = url
    if downgrade:
        command.downgrade(config, revision)
    else:
        command.upgrade(config, revision)


@pytest.fixture(scope="session", autouse=True)
def database():
    """Fresh schema built from the Alembic migrations (not create_all)."""
    from backend.db.session import Base, engine
    from backend.db import models  # noqa: F401
    url = os.environ["DATABASE_URL"]
    with engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.exec_driver_sql(f'DROP TABLE IF EXISTS {table.name}' + (" CASCADE" if url.startswith("postgresql") else ""))
        connection.exec_driver_sql("DROP TABLE IF EXISTS alembic_version")
    run_migrations(url)
    yield engine


@pytest.fixture(autouse=True)
def clean_state(database):
    """Empty every table and reset rate limits before each test."""
    from backend.core.security import rate_limiter
    from backend.db.session import Base
    with database.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())
    rate_limiter.reset()
    import shutil
    shutil.rmtree(Path(os.environ["STORAGE_DIR"]) / "resumes", ignore_errors=True)
    yield


def _client():
    from fastapi.testclient import TestClient
    import backend.main as main
    return TestClient(main.app, headers=CSRF)


def register(client, role="candidate", email=None, password=PASSWORD, name="Test User"):
    email = email or f"{role}-{uuid.uuid4().hex[:8]}@example.com"
    response = client.post("/auth/register", json={
        "email": email, "password": password, "display_name": name, "role": role})
    assert response.status_code == 201, response.text
    return email


@pytest.fixture
def anon_client():
    return _client()


@pytest.fixture
def client():
    """Signed-in candidate."""
    c = _client()
    register(c, "candidate")
    return c


@pytest.fixture
def other_client():
    """A second, unrelated candidate."""
    c = _client()
    register(c, "candidate")
    return c


@pytest.fixture
def recruiter_client():
    c = _client()
    register(c, "recruiter")
    return c


# ------------------------------------------------------------------
# Gemini test double (the real provider is never called by the suite)
# ------------------------------------------------------------------

COACH_JSON = {
    "overall_summary": "A backend profile with clear Python and FastAPI experience.",
    "sections": [
        {"area": "skills_presentation", "assessment": "Skills are listed clearly.",
         "evidence": ["Python, FastAPI, Docker"], "suggestions": ["Consider grouping skills by area."], "confidence": "high"},
        {"area": "measurable_impact", "assessment": "Few results are quantified.",
         "evidence": ["Increased revenue by 300%"], "suggestions": ["Consider adding your real figures."], "confidence": "medium"},
    ],
    "missing_evidence": ["Kubernetes"],
    "top_suggestions": ["Quantify results"],
    "uncertainties": [],
}
ROADMAP_JSON = {
    "goal": "Become a backend engineer",
    "summary": "Close the Kubernetes gap first.",
    "steps": [{"order": 1, "skill": "Kubernetes", "why_it_matters": "Deployments use it. See https://example.com/course",
               "learning_sequence": ["Pods", "Deployments"], "practice_activity": "Deploy your API to a local cluster",
               "estimated_effort": "about 2 weeks part-time", "completion_criteria": ["App runs on kind"]}],
    "notes": [],
}


class FakeGemini:
    def __init__(self):
        self.prompts = []
        self.error = None        # exception to raise instead of answering
        self.text = None         # raw text to return instead of the default JSON

    def __call__(self, prompt, timeout, response_schema=None, max_output_tokens=4096):
        import json
        self.prompts.append(prompt)
        if self.error is not None:
            raise self.error
        if self.text is not None:
            return self.text
        return json.dumps(ROADMAP_JSON if "career mentor" in prompt else COACH_JSON)


@pytest.fixture
def fake_gemini(monkeypatch):
    """Configured Gemini whose calls are recorded; set .error or .text to simulate failures."""
    from backend.core.config import settings
    from backend.services import gemini_client
    fake = FakeGemini()
    monkeypatch.setattr(settings, "gemini_api_key", "test-key-not-real")
    monkeypatch.setattr(gemini_client, "call_provider", fake)
    monkeypatch.setattr(gemini_client.time, "sleep", lambda s: None)
    return fake
