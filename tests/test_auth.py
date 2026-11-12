"""Phase 3: registration, sign-in, sessions, roles and CSRF protection."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from backend.core.config import settings
from backend.core.security import hash_token
from backend.db.models import AuditEvent, User, UserSession
from backend.db.session import SessionLocal
from tests.conftest import CSRF, PASSWORD, _client, register


def test_register_sets_httponly_session_cookie_and_hashes_password(anon_client):
    response = anon_client.post("/auth/register", json={
        "email": "Asha@Example.com", "password": PASSWORD, "display_name": "Asha", "role": "candidate"})
    assert response.status_code == 201
    cookie = response.headers["set-cookie"]
    assert settings.session_cookie_name in cookie
    assert "HttpOnly" in cookie and "samesite=lax" in cookie.lower()
    assert response.json()["data"]["email"] == "asha@example.com"
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "asha@example.com"))
        assert user.password_hash.startswith("$argon2id$")
        assert PASSWORD not in user.password_hash
        token = anon_client.cookies.get(settings.session_cookie_name)
        stored = db.scalar(select(UserSession).where(UserSession.user_id == user.id))
        assert stored.token_hash == hash_token(token) and stored.token_hash != token


@pytest.mark.parametrize("payload, status", [
    ({"email": "not-an-email", "password": PASSWORD, "display_name": "A B", "role": "candidate"}, 422),
    ({"email": "a@b.com", "password": "short", "display_name": "A B", "role": "candidate"}, 422),
    ({"email": "a@b.com", "password": PASSWORD, "display_name": "A B", "role": "admin"}, 422),
    ({"email": "a@b.com", "password": "aaaaaaaaaaaa", "display_name": "A B", "role": "candidate"}, 400),
    ({"email": "a@b.com", "password": PASSWORD, "display_name": " ", "role": "candidate"}, 422),
])
def test_registration_validation(anon_client, payload, status):
    assert anon_client.post("/auth/register", json=payload).status_code == status


def test_duplicate_email_is_rejected_case_insensitively(anon_client):
    register(anon_client, email="dup@example.com")
    response = _client().post("/auth/register", json={
        "email": "DUP@example.com", "password": PASSWORD, "display_name": "Other", "role": "recruiter"})
    assert response.status_code == 409
    assert response.json()["error_code"] == "email_taken"


def test_login_logout_and_protected_routes(anon_client):
    assert anon_client.get("/auth/me").status_code == 401
    register(anon_client, email="login@example.com")
    anon_client.post("/auth/logout")
    assert anon_client.get("/auth/me").status_code == 401
    assert anon_client.get("/resumes").status_code == 401

    response = anon_client.post("/auth/login", json={"email": "LOGIN@example.com", "password": PASSWORD})
    assert response.status_code == 200
    assert anon_client.get("/auth/me").json()["data"]["email"] == "login@example.com"


def test_logout_revokes_the_session_server_side(anon_client):
    register(anon_client)
    token = anon_client.cookies.get(settings.session_cookie_name)
    anon_client.post("/auth/logout")
    replay = _client()
    replay.cookies.set(settings.session_cookie_name, token)
    response = replay.get("/auth/me")
    assert response.status_code == 401
    assert response.json()["error_code"] == "session_revoked"


def test_wrong_password_and_unknown_email_get_the_same_answer(anon_client):
    register(anon_client, email="known@example.com")
    fresh = _client()
    wrong = fresh.post("/auth/login", json={"email": "known@example.com", "password": "wrong password!"})
    unknown = fresh.post("/auth/login", json={"email": "nobody@example.com", "password": "wrong password!"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["message"] == unknown.json()["message"]
    assert wrong.json()["error_code"] == unknown.json()["error_code"] == "invalid_credentials"


def test_expired_session_is_rejected(anon_client):
    register(anon_client)
    with SessionLocal() as db:
        for session in db.scalars(select(UserSession)):
            session.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    response = anon_client.get("/auth/me")
    assert response.status_code == 401
    assert response.json()["error_code"] == "session_expired"


def test_logout_all_ends_every_device(anon_client):
    email = register(anon_client)
    second = _client()
    second.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert second.get("/auth/me").status_code == 200
    anon_client.post("/auth/logout_all")
    assert second.get("/auth/me").status_code == 401


def test_deactivated_account_cannot_sign_in(anon_client):
    email = register(anon_client)
    with SessionLocal() as db:
        db.scalar(select(User).where(User.email == email)).status = "deactivated"
        db.commit()
    assert anon_client.get("/auth/me").status_code == 401
    assert _client().post("/auth/login", json={"email": email, "password": PASSWORD}).status_code == 401


def test_login_is_rate_limited(anon_client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_login_per_minute", 3)
    for _ in range(3):
        anon_client.post("/auth/login", json={"email": "x@example.com", "password": "nope nope nope"})
    response = anon_client.post("/auth/login", json={"email": "x@example.com", "password": "nope nope nope"})
    assert response.status_code == 429
    assert response.json()["error_code"] == "rate_limited"


def test_state_changing_requests_need_the_csrf_header(anon_client):
    from fastapi.testclient import TestClient
    import backend.main as main
    bare = TestClient(main.app)  # no X-Requested-With header
    response = bare.post("/auth/login", json={"email": "a@b.com", "password": PASSWORD})
    assert response.status_code == 403
    assert response.json()["error_code"] == "csrf_header_missing"
    assert bare.get("/health").status_code == 200


def test_roles_are_enforced_on_the_server(client, recruiter_client):
    job = {"job_description": "Python developer", "candidates": [{"candidate_id": "a", "resume_text": "Python"}]}
    assert client.post("/rank_candidates", json=job).status_code == 403
    assert client.post("/rank_candidates", json=job).json()["error_code"] == "wrong_role"
    assert recruiter_client.get("/resumes").status_code == 403
    assert recruiter_client.get("/analyses").status_code == 403
    assert recruiter_client.get("/consents").status_code == 403


def test_unauthenticated_users_cannot_use_resume_endpoints(anon_client):
    assert anon_client.post("/analyze_resume", json={"resume_text": "Python"}).status_code == 401
    assert anon_client.post("/upload_resume", files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")}).status_code == 401
    assert anon_client.get("/health").status_code == 200


def test_login_is_audited_without_secrets(anon_client):
    email = register(anon_client)
    _client().post("/auth/login", json={"email": email, "password": PASSWORD})
    with SessionLocal() as db:
        events = db.scalars(select(AuditEvent)).all()
    actions = {e.action for e in events}
    assert {"account_registered", "login"} <= actions
    assert all(PASSWORD not in str(e.details) for e in events)
