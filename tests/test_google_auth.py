"""Google OIDC route tests with a deterministic provider double (no network)."""

from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from backend.core.config import settings
from backend.core.security import hash_token
from backend.db.models import GoogleIdentity, GoogleOAuthPending, User, UserSession
from backend.db.session import SessionLocal
from tests.conftest import CSRF, PASSWORD, _client, register


GOOD_CLAIMS = {
    "sub": "google-subject-123",
    "email": "google.user@example.test",
    "email_verified": True,
    "name": "Google User",
    "iss": "https://accounts.google.com",
    "aud": "test-client-id",
    "exp": 4_102_444_800,
}


class FakeGoogleClient:
    """Mocks only provider I/O while exercising browser state/cookie handling."""

    def __init__(self, claims=None):
        self.claims = claims or GOOD_CLAIMS.copy()

    async def authorize_redirect(self, request, redirect_uri, **kwargs):
        state = "test-state-" + str(len(request.session))
        request.session["test_oauth_state"] = state
        request.session["test_oauth_nonce"] = "nonce-once"
        request.session["test_oauth_code_verifier"] = "pkce-verifier"
        url = "https://accounts.google.com/o/oauth2/v2/auth?" + (
            f"client_id=test-client-id&redirect_uri={redirect_uri}&response_type=code"
            f"&scope=openid+email+profile&state={state}&nonce=nonce-once"
            "&code_challenge=challenge&code_challenge_method=S256"
        )
        return RedirectResponse(url)

    async def authorize_access_token(self, request, **kwargs):
        if request.query_params.get("error"):
            raise ValueError("Provider cancelled")
        expected = request.session.pop("test_oauth_state", None)
        if not expected or request.query_params.get("state") != expected:
            raise ValueError("Invalid OAuth state")
        assert request.session.pop("test_oauth_nonce", None) == "nonce-once"
        assert request.session.pop("test_oauth_code_verifier", None) == "pkce-verifier"
        assert kwargs.get("leeway") == 0
        return {"userinfo": self.claims}


def _enable_google(monkeypatch, claims=None):
    monkeypatch.setattr(settings, "google_oauth_enabled", True)
    monkeypatch.setattr(settings, "google_client_id", "test-client-id")
    monkeypatch.setattr(settings, "google_client_secret", "test-client-secret")
    monkeypatch.setattr(settings, "google_redirect_uri", "http://localhost:8000/auth/google/callback")
    monkeypatch.setattr(settings, "google_frontend_url", "http://localhost:5173")
    from backend.routers import google_auth
    fake = FakeGoogleClient(claims)
    monkeypatch.setattr(google_auth, "_google_client", lambda: fake)
    return fake


def _start(client):
    response = client.get("/auth/google/start", follow_redirects=False)
    assert response.status_code == 307 or response.status_code == 302
    location = response.headers["location"]
    return parse_qs(urlsplit(location).query)["state"][0]


def _callback(client, state):
    return client.get(f"/auth/google/callback?code=fake-code&state={state}", follow_redirects=False)


@pytest.mark.parametrize("role", ["candidate", "recruiter"])
def test_new_google_user_completes_role_onboarding_without_fake_password(monkeypatch, role):
    _enable_google(monkeypatch)
    client = _client()
    status = client.get("/auth/google/status")
    assert status.status_code == 200 and status.json()["data"]["enabled"] is True

    state = _start(client)
    callback = _callback(client, state)
    assert callback.status_code == 303
    assert callback.headers["location"] == "http://localhost:5173/auth/google/onboarding"
    assert "HttpOnly" in callback.headers["set-cookie"]
    assert "ts_google_onboarding=" in callback.headers["set-cookie"]

    result = client.post("/auth/google/complete", json={"role": role, "organization": "Example Org"}, headers=CSRF)
    assert result.status_code == 201, result.text
    user_data = result.json()["data"]
    assert user_data["role"] == role
    assert user_data["email"] == GOOD_CLAIMS["email"]
    assert user_data["has_password"] is False
    with SessionLocal() as db:
        user = db.get(User, user_data["id"])
        identity = db.scalar(select(GoogleIdentity).where(GoogleIdentity.subject == GOOD_CLAIMS["sub"]))
        session = db.scalar(select(UserSession).where(UserSession.user_id == user.id))
        assert user.password_hash is None
        assert user.organization == ("Example Org" if role == "recruiter" else None)
        assert identity.user_id == user.id
        assert session.auth_method == "google"


def test_returning_google_identity_uses_existing_user_and_role(monkeypatch, anon_client):
    _enable_google(monkeypatch)
    email = register(anon_client, role="recruiter", name="Original Recruiter")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        user_id = user.id
        db.add(GoogleIdentity(user_id=user.id, subject=GOOD_CLAIMS["sub"]))
        db.commit()

    state = _start(anon_client)
    response = _callback(anon_client, state)
    assert response.headers["location"] == "http://localhost:5173/auth/google/callback?error=signed_in"
    current = anon_client.get("/auth/me")
    assert current.status_code == 200
    assert current.json()["data"]["id"] == user_id
    assert current.json()["data"]["role"] == "recruiter"


def test_matching_email_does_not_automatically_link_existing_password_account(monkeypatch, anon_client):
    claims = {**GOOD_CLAIMS, "email": "existing@example.test"}
    _enable_google(monkeypatch, claims)
    register(anon_client, email="existing@example.test")
    response = _callback(anon_client, _start(anon_client))
    assert "error=account_exists" in response.headers["location"]
    with SessionLocal() as db:
        assert db.scalar(select(GoogleIdentity.id).where(GoogleIdentity.subject == claims["sub"])) is None


def test_account_link_requires_password_proof_and_maps_stable_subject(monkeypatch, anon_client):
    _enable_google(monkeypatch)
    email = register(anon_client)
    wrong = anon_client.post("/auth/google/link/start", json={"current_password": "wrong password"}, headers=CSRF)
    assert wrong.status_code == 401

    response = anon_client.post("/auth/google/link/start", json={"current_password": PASSWORD}, headers=CSRF)
    assert response.status_code == 200, response.text
    authorization_url = response.json()["data"]["authorization_url"]
    state = parse_qs(urlsplit(authorization_url).query)["state"][0]
    callback = _callback(anon_client, state)
    assert "error=linked" in callback.headers["location"]
    current = anon_client.get("/auth/me").json()["data"]
    assert current["email"] == email
    assert current["google_linked"] is True
    with SessionLocal() as db:
        identity = db.scalar(select(GoogleIdentity).where(GoogleIdentity.subject == GOOD_CLAIMS["sub"]))
        assert identity.user_id == current["id"]


def test_link_cannot_take_an_identity_owned_by_another_user(monkeypatch, anon_client):
    _enable_google(monkeypatch)
    first_email = register(anon_client)
    with SessionLocal() as db:
        owner = db.scalar(select(User).where(User.email == first_email))
        db.add(GoogleIdentity(user_id=owner.id, subject=GOOD_CLAIMS["sub"]))
        db.commit()
    second = _client()
    register(second, email="second@example.test")
    link = second.post("/auth/google/link/start", json={"current_password": PASSWORD}, headers=CSRF)
    state = parse_qs(urlsplit(link.json()["data"]["authorization_url"]).query)["state"][0]
    callback = _callback(second, state)
    assert "error=google_identity_in_use" in callback.headers["location"]
    assert second.get("/auth/me").json()["data"]["email"] == "second@example.test"


@pytest.mark.parametrize("claims", [
    {**GOOD_CLAIMS, "email_verified": False},
    {**GOOD_CLAIMS, "sub": ""},
    {**GOOD_CLAIMS, "email": ""},
])
def test_unverified_or_incomplete_google_identity_is_rejected(monkeypatch, anon_client, claims):
    _enable_google(monkeypatch, claims)
    response = _callback(anon_client, _start(anon_client))
    assert "error=sign_in_failed" in response.headers["location"]
    assert anon_client.get("/auth/me").status_code == 401


def test_invalid_state_and_cancelled_provider_do_not_create_identity(monkeypatch, anon_client):
    _enable_google(monkeypatch)
    state = _start(anon_client)
    bad = _callback(anon_client, "attacker-state")
    assert "error=sign_in_failed" in bad.headers["location"]
    cancelled = anon_client.get(f"/auth/google/callback?error=access_denied&state={state}", follow_redirects=False)
    assert "error=sign_in_failed" in cancelled.headers["location"]
    with SessionLocal() as db:
        assert db.scalar(select(GoogleIdentity.id)) is None
        assert db.scalar(select(GoogleOAuthPending.id)) is None


def test_expired_onboarding_token_is_rejected(anon_client):
    token = "expired-one-time-token"
    with SessionLocal() as db:
        db.add(GoogleOAuthPending(
            subject="expired-subject", email="expired@example.test", display_name="Expired",
            token_hash=hash_token(token), expires_at=datetime.now(timezone.utc) - timedelta(seconds=1),
        ))
        db.commit()
    anon_client.cookies.set("ts_google_onboarding", token, path="/auth/google")
    response = anon_client.post("/auth/google/complete", json={"role": "candidate"}, headers=CSRF)
    assert response.status_code == 401
    assert response.json()["error_code"] == "google_onboarding_expired"


def test_google_auth_is_disabled_by_default_and_does_not_break_password_login(anon_client):
    # The test environment uses the opt-out default unless configured per test.
    assert settings.google_oauth_enabled is False
    status = anon_client.get("/auth/google/status")
    assert status.status_code == 200
    assert status.json()["data"]["enabled"] is False
    login_response = anon_client.post("/auth/login", json={
        "email": "absent@example.test", "password": PASSWORD,
    }, headers=CSRF)
    assert login_response.status_code == 401


def test_authlib_client_uses_only_required_scopes_and_s256_pkce(monkeypatch):
    monkeypatch.setattr(settings, "google_client_id", "test-client-id")
    monkeypatch.setattr(settings, "google_client_secret", "test-client-secret")
    from backend.routers.google_auth import _google_client

    client = _google_client()
    assert client.client_id == "test-client-id"
    assert client.client_kwargs["scope"] == "openid email profile"
    assert client.client_kwargs["code_challenge_method"] == "S256"


def test_production_refuses_enabled_oauth_without_complete_secrets():
    from backend.core.config import Settings

    config = Settings(
        app_env="production",
        database_url="postgresql+psycopg://app:example-only@db.example.test/app",
        session_cookie_secure=True,
        cors_origins=["https://talentsync.meghnatomar.live"],
        google_oauth_enabled=True,
        google_frontend_url="https://talentsync.meghnatomar.live",
        google_redirect_uri="https://api.talentsync.meghnatomar.live/auth/google/callback",
    )
    problems = config.production_problems()
    assert "GOOGLE_CLIENT_ID is required when GOOGLE_OAUTH_ENABLED=true" in problems
    assert "GOOGLE_CLIENT_SECRET is required when GOOGLE_OAUTH_ENABLED=true" in problems
    assert "GOOGLE_OAUTH_SESSION_SECRET is required when GOOGLE_OAUTH_ENABLED=true" in problems
