"""Phase 7: security and production hardening."""

import os
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from tests.conftest import CSRF, PASSWORD, ROOT, _client, register

PUBLIC = {("GET", "/"), ("GET", "/health"), ("GET", "/ready"), ("POST", "/auth/register"),
          ("POST", "/auth/login"), ("POST", "/auth/logout"),
          ("GET", "/auth/google/status"), ("GET", "/auth/google/start"),
          ("GET", "/auth/google/callback"), ("POST", "/auth/google/complete")}


def _routes():
    """Every API operation, from the generated OpenAPI schema (includes all routers)."""
    import backend.main as main
    for path, operations in main.app.openapi()["paths"].items():
        for method in operations:
            yield method.upper(), path


def _fill(path):
    return path.replace("{", "").replace("}", "")  # any value: the auth check runs first


# ------------------------------------------------------------------
# Authorization sweep: every route, not a hand-picked list
# ------------------------------------------------------------------

def test_every_non_public_route_requires_sign_in(anon_client):
    checked = 0
    for method, path in _routes():
        if (method, path) in PUBLIC:
            continue
        response = anon_client.request(method, _fill(path), json={})
        assert response.status_code == 401, f"{method} {path} -> {response.status_code}"
        checked += 1
    assert checked >= 40


def test_recruiter_routes_reject_candidates_and_candidate_routes_reject_recruiters(client, recruiter_client):
    recruiter_only = [(m, p) for m, p in _routes() if p.startswith("/jobs") or p == "/rank_candidates"]
    candidate_only = [(m, p) for m, p in _routes()
                      if p.startswith(("/resumes", "/analyses", "/ai/", "/consents"))
                      or p in ("/resume_feedback", "/career_roadmap")]
    assert len(recruiter_only) >= 15 and len(candidate_only) >= 15
    for method, path in recruiter_only:
        assert client.request(method, _fill(path), json={}).status_code in (403, 422), f"{method} {path}"
    for method, path in candidate_only:
        assert recruiter_client.request(method, _fill(path), json={}).status_code in (403, 422), f"{method} {path}"


def test_role_check_runs_before_body_validation(client, recruiter_client):
    # 403 (not 422) proves the role is checked even for a malformed body
    assert client.post("/jobs", json={}).status_code == 403
    assert recruiter_client.post("/analyses", json={}).status_code == 403


# ------------------------------------------------------------------
# Headers, sizes, production configuration
# ------------------------------------------------------------------

def test_security_headers_on_api_responses(client):
    response = client.get("/auth/me")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["Cache-Control"] == "no-store"
    assert "default-src 'none'" in response.headers["Content-Security-Policy"]
    assert "Strict-Transport-Security" not in response.headers  # only when served over HTTPS


def test_security_headers_also_on_early_rejections(anon_client):
    response = anon_client.post("/auth/login", json={}, headers={"X-Requested-With": ""})
    assert response.status_code == 403
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_cors_headers_on_early_rejections(anon_client):
    origin = "http://localhost:5173"
    response = anon_client.post("/auth/login", content=b"{}", headers={
        "Origin": origin, "Content-Type": "application/json", "Content-Length": str(10 ** 8)})
    assert response.status_code == 413
    assert response.headers.get("access-control-allow-origin") == origin


def test_docs_page_keeps_working_without_strict_csp(anon_client):
    response = anon_client.get("/docs")
    assert response.status_code == 200
    assert "Content-Security-Policy" not in response.headers


def test_oversized_json_body_is_rejected_before_parsing(client):
    from backend.core.config import settings
    body = b'{"resume_text": "' + b"a" * (settings.max_json_body_bytes + 10) + b'"}'
    response = client.post("/analyze_resume", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 413
    assert response.json()["error_code"] == "request_too_large"


def test_oversized_multipart_body_is_rejected(recruiter_client):
    from backend.core.config import settings
    limit = settings.max_batch_files * settings.max_upload_bytes + 1_048_576
    response = recruiter_client.post("/upload_resume", content=b"x", headers={
        "Content-Type": "multipart/form-data; boundary=x", "Content-Length": str(limit + 1)})
    assert response.status_code == 413


def test_text_fields_are_bounded(client, recruiter_client, monkeypatch):
    from backend.core.config import settings
    monkeypatch.setattr(settings, "max_json_body_bytes", 10 ** 7)
    too_long = "word " * (settings.max_resume_text_chars // 5 + 1)
    response = client.post("/analyze_resume", json={"resume_text": too_long})
    assert response.status_code == 422
    assert too_long[:200] not in response.text  # the input is not echoed
    response = recruiter_client.post("/rank_candidates", json={
        "job_description": "x" * 20001, "candidates": [{"candidate_id": "a", "resume_text": "Python"}]})
    assert response.status_code == 422


def test_production_settings_are_checked():
    from backend.core.config import Settings
    unsafe = Settings(app_env="production", session_cookie_secure=False,
                      cors_origins=["http://localhost:5173"],
                      database_url="postgresql+psycopg://talentsync:CHANGE_ME@db:5432/talentsync")
    problems = " ".join(unsafe.production_problems())
    assert "SESSION_COOKIE_SECURE" in problems and "https" in problems and "placeholder" in problems
    safe = Settings(app_env="production", session_cookie_secure=True,
                    cors_origins=["https://talentsync.example.org"],
                    database_url="postgresql+psycopg://talentsync:s3cr3t-Long-value@db:5432/talentsync")
    assert safe.is_production and safe.production_problems() == []
    assert Settings().is_production is False


def test_production_app_refuses_unsafe_settings_and_hides_docs(tmp_path):
    import subprocess
    import sys
    code = "import backend.main as m; print(m.app.docs_url, m.app.openapi_url)"
    env = {**os.environ, "APP_ENV": "production", "DATABASE_URL": os.environ["DATABASE_URL"]}
    unsafe = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True)
    assert unsafe.returncode != 0 and "Unsafe production configuration" in unsafe.stderr
    env.update({"SESSION_COOKIE_SECURE": "true", "CORS_ORIGINS": '["https://talentsync.example.org"]',
                "DATABASE_URL": "postgresql+psycopg://ts:s3cr3t-Long-value@localhost:1/ts"})
    safe = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True)
    assert safe.returncode == 0, safe.stderr[-500:]
    assert safe.stdout.split() == ["None", "None"]


# ------------------------------------------------------------------
# Sign-in throttling and the rate limiter
# ------------------------------------------------------------------

def test_sign_in_is_limited_per_account_across_addresses(anon_client, monkeypatch):
    from backend.core.config import settings
    email = register(_client())
    monkeypatch.setattr(settings, "rate_limit_login_per_minute", 1000)  # simulate many addresses
    monkeypatch.setattr(settings, "rate_limit_login_per_account", 5)
    for _ in range(5):
        assert anon_client.post("/auth/login", json={"email": email, "password": "wrong password!!"}).status_code == 401
    blocked = anon_client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert blocked.status_code == 429 and blocked.json()["error_code"] == "rate_limited"
    # Other accounts are unaffected; unknown emails get the same limit (no enumeration)
    other = register(_client())
    assert anon_client.post("/auth/login", json={"email": other, "password": PASSWORD}).status_code == 200
    for _ in range(5):
        anon_client.post("/auth/login", json={"email": "nobody@example.com", "password": "x" * 12})
    assert anon_client.post("/auth/login", json={"email": "Nobody@example.com ", "password": "x" * 12}).status_code == 429


def test_rate_limiter_prunes_stale_keys(monkeypatch):
    from backend.core.security import RateLimiter
    limiter = RateLimiter()
    monkeypatch.setattr(RateLimiter, "PRUNE_AT", 100)
    clock = [1000.0]
    monkeypatch.setattr("backend.core.security.time.monotonic", lambda: clock[0])
    for i in range(100):
        limiter.hit(f"ip-{i}", 5)
    clock[0] += RateLimiter.MAX_WINDOW + 1
    limiter.hit("new", 5)
    assert limiter.size() == 1


# ------------------------------------------------------------------
# Parser hardening
# ------------------------------------------------------------------

def test_ocr_renders_huge_pages_at_bounded_size():
    import fitz
    from pdf_parser.ocr_parser import MAX_RENDER_SIDE_PX, page_matrix
    doc = fitz.open()
    huge = doc.new_page(width=14000, height=14000)   # about 194 x 194 inches
    pix = huge.get_pixmap(matrix=page_matrix(huge))
    assert max(pix.width, pix.height) <= MAX_RENDER_SIDE_PX
    letter = fitz.open().new_page(width=612, height=792)
    assert page_matrix(letter).a == 1.0              # normal pages are not enlarged or shrunk


def test_ocr_time_budget_stops_starting_new_pages(tmp_path, monkeypatch):
    import fitz
    from pdf_parser import ocr_parser

    class SlowReader:
        calls = 0

        def readtext(self, image):
            SlowReader.calls += 1
            clock[0] += 10
            return [(None, "scanned words", 0.9)]

    clock = [0.0]
    monkeypatch.setattr(ocr_parser.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(ocr_parser, "get_ocr_reader", lambda: SlowReader())
    doc = fitz.open()
    for _ in range(5):
        doc.new_page()
    path = tmp_path / "scan.pdf"
    doc.save(path)
    result = ocr_parser.extract_text_with_ocr(str(path), max_pages=5, time_budget_seconds=15)
    assert SlowReader.calls == 2 and result["time_budget_exhausted"] is True
    assert result["success"] is True


# ------------------------------------------------------------------
# Retention and storage consistency (backend/maintenance.py)
# ------------------------------------------------------------------

def test_purge_deletes_only_old_ended_sessions_and_old_audit_events(client):
    from backend import maintenance
    from backend.db.models import AuditEvent, User, UserSession
    from backend.db.session import SessionLocal
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        user = db.query(User).first()
        db.add_all([
            UserSession(token_hash="a" * 64, user_id=user.id, created_at=now - timedelta(days=60),
                        expires_at=now - timedelta(days=59)),                       # expired long ago
            UserSession(token_hash="b" * 64, user_id=user.id, created_at=now - timedelta(days=40),
                        expires_at=now + timedelta(days=1), revoked_at=now - timedelta(days=40)),  # signed out long ago
            UserSession(token_hash="c" * 64, user_id=user.id, expires_at=now - timedelta(days=1)),  # recent
            AuditEvent(actor_id=user.id, action="login", created_at=now - timedelta(days=400)),
        ])
        db.commit()
    assert maintenance.purge(dry_run=True) == {"sessions": 2, "audit_events": 1}
    assert maintenance.purge() == {"sessions": 2, "audit_events": 1}
    assert maintenance.purge() == {"sessions": 0, "audit_events": 0}
    assert client.get("/auth/me").status_code == 200  # the live session is kept


def test_check_storage_finds_orphans_and_missing_files(client):
    from backend import maintenance
    from backend.storage import LocalFileStorage
    pdf = (ROOT / "sample_resume" / "sample.pdf").read_bytes()
    assert client.post("/resumes", files={"file": ("cv.pdf", pdf, "application/pdf")}, headers=CSRF).status_code == 201
    storage = LocalFileStorage()
    orphan = storage.save(b"%PDF-1.4 orphan")
    assert maintenance.check_storage() == {"missing": [], "orphans": [orphan]}
    assert maintenance.check_storage(delete_orphans=True)["orphans"] == [orphan]
    assert not storage.exists(orphan)
    stored = next(storage.root.glob("*/*.pdf"))
    stored.unlink()
    assert maintenance.check_storage()["missing"] == [stored.name]


@pytest.mark.skipif(not os.environ["DATABASE_URL"].startswith("postgresql") or not shutil.which("pg_dump"),
                    reason="Backup/restore drill needs TEST_DATABASE_URL (PostgreSQL) and pg_dump on PATH")
def test_backup_and_restore_round_trip(client, tmp_path):
    from backend import maintenance
    from backend.storage import LocalFileStorage
    pdf = (ROOT / "sample_resume" / "sample.pdf").read_bytes()
    resume = client.post("/resumes", files={"file": ("cv.pdf", pdf, "application/pdf")}, headers=CSRF).json()["data"]
    target = maintenance.backup(str(tmp_path))
    # Lose the data: delete the resume (row and file)
    assert client.delete(f"/resumes/{resume['id']}").status_code == 200
    assert client.get(f"/resumes/{resume['id']}").status_code == 404
    result = maintenance.restore(str(target))
    assert result["matches_manifest"] is True
    assert client.get(f"/resumes/{resume['id']}").status_code == 200
    assert maintenance.check_storage()["missing"] == []
    # A changed backup is refused
    (target / "storage.zip").write_bytes(b"tampered")
    with pytest.raises(SystemExit, match="Checksum mismatch"):
        maintenance.restore(str(target))
    assert LocalFileStorage().root.exists()


def test_request_id_header_matches_the_log_line(client):
    from backend.core.config import settings
    from backend.core.logger import logger
    response = client.get("/auth/me")
    request_id = response.headers["X-Request-ID"]
    assert len(request_id) == 16
    for handler in logger.handlers:
        handler.flush()
    log = Path(settings.log_path).read_text(encoding="utf-8")
    assert f"request id={request_id} method=GET path=/auth/me status=200" in log
