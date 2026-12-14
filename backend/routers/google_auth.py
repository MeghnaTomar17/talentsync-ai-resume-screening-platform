"""Opt-in Google OpenID Connect login, onboarding and explicitly proved linking."""

import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.auth import _aware, _session_from_request, audit, create_session, get_current_user, rate_limit
from backend.core.config import settings
from backend.core.exceptions import AuthenticationError, ConflictError, InvalidInputError
from backend.core.responses import APIResponse, build_response, start_timer
from backend.core.security import hash_token, verify_password
from backend.db.models import GoogleIdentity, GoogleOAuthPending, User, UserSession, utcnow
from backend.db.session import get_db
from backend.models import GoogleAuthStatus, GoogleLinkRequest, GoogleOnboardingRequest, UserOut
from backend.routers.auth import normalize_email, user_out

router = APIRouter(prefix="/auth/google", tags=["auth"])
PENDING_COOKIE = "ts_google_onboarding"
PENDING_TTL_SECONDS = 300
GOOGLE_ISSUER_OPTIONS = {"iss": {"values": ["https://accounts.google.com", "accounts.google.com"]}}


def _frontend(path: str, *, error: str | None = None) -> RedirectResponse:
    """Redirect only to the configured first-party frontend origin."""
    url = f"{settings.google_frontend_url.rstrip('/')}{path}"
    if error:
        url += f"?error={quote(error, safe='')}"
    return RedirectResponse(url, status_code=303)


def _require_enabled() -> None:
    if (not settings.google_oauth_enabled or not settings.google_client_id
            or not settings.google_client_secret or not settings.google_redirect_uri):
        raise InvalidInputError("Google sign-in is not enabled.", code="google_auth_disabled")


def _google_client():
    # Lazy import keeps password authentication usable when the optional feature
    # is disabled or its development dependency has not been installed yet.
    from authlib.integrations.starlette_client import OAuth

    oauth = OAuth()
    oauth.register(
        name="google",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile", "code_challenge_method": "S256"},
    )
    return oauth.create_client("google")


def _clear_pending_cookie(response: Response) -> None:
    response.delete_cookie(PENDING_COOKIE, path="/auth/google", secure=settings.session_cookie_secure,
                           httponly=True, samesite="lax")


def _set_pending_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        PENDING_COOKIE, token, max_age=PENDING_TTL_SECONDS, path="/auth/google",
        httponly=True, secure=settings.session_cookie_secure, samesite="lax",
    )


@router.get("/status", response_model=APIResponse[GoogleAuthStatus])
def google_auth_status():
    start_time = start_timer()
    enabled = bool(settings.google_oauth_enabled and settings.google_client_id
                   and settings.google_client_secret and settings.google_redirect_uri)
    return build_response(success=True, message="Google sign-in status", data=GoogleAuthStatus(enabled=enabled),
                          start_time=start_time)


@router.get("/start", dependencies=[Depends(rate_limit("google_auth", "rate_limit_login_per_minute", per_user=False))])
async def google_auth_start(request: Request, db: Session = Depends(get_db)):
    _require_enabled()
    db.execute(delete(GoogleOAuthPending).where(GoogleOAuthPending.expires_at <= utcnow()))
    db.commit()
    request.session.clear()
    client = _google_client()
    # Authlib creates an unpredictable state and nonce, persists both in the
    # signed HttpOnly transient session, and creates an S256 PKCE verifier.
    return await client.authorize_redirect(request, settings.google_redirect_uri, prompt="select_account")


@router.post("/link/start", dependencies=[Depends(rate_limit("google_auth", "rate_limit_login_per_minute"))])
async def google_link_start(
    body: GoogleLinkRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_enabled()
    if not user.password_hash or not verify_password(user.password_hash, body.current_password):
        raise AuthenticationError("Confirm this account's password before linking Google.",
                                  code="invalid_credentials")
    current = _session_from_request(request, db)
    if current is None:
        raise AuthenticationError()
    if db.scalar(select(GoogleIdentity.id).where(GoogleIdentity.user_id == user.id)):
        raise ConflictError("A Google identity is already linked to this account.", code="google_identity_linked")
    request.session.clear()
    request.session["google_link_user_id"] = user.id
    request.session["google_link_session_id"] = current.id
    client = _google_client()
    redirect = await client.authorize_redirect(request, settings.google_redirect_uri, prompt="select_account")
    # The frontend must navigate the top-level browser to Google. Returning
    # the URL in JSON avoids trying to follow Google's redirect inside XHR.
    return build_response(
        success=True, message="Continue Google account linking",
        data={"authorization_url": redirect.headers["location"]}, start_time=start_timer(),
    )


@router.get("/callback")
async def google_auth_callback(request: Request, response: Response, db: Session = Depends(get_db)):
    _require_enabled()
    try:
        token = await _google_client().authorize_access_token(
            request, claims_options=GOOGLE_ISSUER_OPTIONS, leeway=0,
        )
        claims = token.get("userinfo")
        if not claims:
            raise ValueError("Missing verified OpenID claims")
        subject = str(claims.get("sub") or "")
        email = normalize_email(str(claims.get("email") or ""))
        if (not subject or len(subject) > 255 or not email or len(email) > 320
                or claims.get("email_verified") is not True):
            raise ValueError("Google account does not provide a verified email identity")
        display_name = str(claims.get("name") or email.split("@", 1)[0]).strip()[:120] or "TalentSync user"
    except Exception:
        # Do not log authorization codes, provider responses, tokens, or claims.
        request.session.clear()
        failure = _frontend("/auth/google/callback", error="sign_in_failed")
        _clear_pending_cookie(failure)
        return failure

    link_user_id = request.session.get("google_link_user_id")
    link_session_id = request.session.get("google_link_session_id")
    request.session.clear()

    identity = db.scalar(select(GoogleIdentity).where(GoogleIdentity.subject == subject))
    if link_user_id:
        current = _session_from_request(request, db)
        linked_user = db.get(User, link_user_id)
        if (current is None or current.id != link_session_id or current.user_id != link_user_id
                or current.revoked_at is not None or _aware(current.expires_at) <= utcnow()
                or linked_user is None or linked_user.status != "active"):
            failure = _frontend("/auth/google/callback", error="link_session_expired")
            _clear_pending_cookie(failure)
            return failure
        email_owner = db.scalar(select(User).where(User.email == email))
        if email_owner is not None and email_owner.id != linked_user.id:
            failure = _frontend("/auth/google/callback", error="email_belongs_to_another_account")
            _clear_pending_cookie(failure)
            return failure
        if identity is not None and identity.user_id != linked_user.id:
            failure = _frontend("/auth/google/callback", error="google_identity_in_use")
            _clear_pending_cookie(failure)
            return failure
        if identity is None:
            db.add(GoogleIdentity(user_id=linked_user.id, subject=subject))
        audit(db, linked_user, "google_identity_linked", "user", linked_user.id)
        db.commit()
        success = _frontend("/auth/google/callback", error="linked")
        _clear_pending_cookie(success)
        return success

    if identity is not None:
        user = db.get(User, identity.user_id)
        if user is None or user.status != "active":
            failure = _frontend("/auth/google/callback", error="account_unavailable")
            _clear_pending_cookie(failure)
            return failure
        user.last_login_at = utcnow()
        create_session(db, user, response, auth_method="google")
        audit(db, user, "google_login", "user", user.id)
        db.commit()
        success = _frontend("/auth/google/callback", error="signed_in")
        _clear_pending_cookie(success)
        # Transfer only the app session cookie; don't copy the injected
        # response's content headers onto the redirect.
        success.raw_headers.extend((name, value) for name, value in response.raw_headers
                                   if name.lower() == b"set-cookie")
        return success

    if db.scalar(select(User.id).where(User.email == email)):
        failure = _frontend("/auth/google/callback", error="account_exists")
        _clear_pending_cookie(failure)
        return failure

    pending_token = secrets.token_urlsafe(32)
    pending = GoogleOAuthPending(
        subject=subject, email=email, display_name=display_name,
        token_hash=hash_token(pending_token),
        expires_at=utcnow() + timedelta(seconds=PENDING_TTL_SECONDS),
    )
    db.add(pending)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        failure = _frontend("/auth/google/callback", error="account_exists")
        _clear_pending_cookie(failure)
        return failure
    onboarding = _frontend("/auth/google/onboarding")
    _set_pending_cookie(onboarding, pending_token)
    return onboarding


@router.post("/complete", response_model=APIResponse[UserOut], status_code=201,
             dependencies=[Depends(rate_limit("register", "rate_limit_register_per_minute", per_user=False))])
def complete_google_onboarding(
    body: GoogleOnboardingRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    token = request.cookies.get(PENDING_COOKIE)
    if not token:
        raise AuthenticationError("Google sign-in expired. Start again.", code="google_onboarding_expired")
    pending = db.scalar(select(GoogleOAuthPending).where(GoogleOAuthPending.token_hash == hash_token(token)))
    if pending is None or _aware(pending.expires_at) <= utcnow():
        if pending is not None:
            db.delete(pending)
            db.commit()
        raise AuthenticationError("Google sign-in expired. Start again.", code="google_onboarding_expired")
    if db.scalar(select(User.id).where(User.email == pending.email)):
        db.delete(pending)
        db.commit()
        raise ConflictError("An account already uses this email. Sign in and link Google from account settings.",
                            code="email_taken")
    user = User(
        email=pending.email,
        password_hash=None,
        role=body.role,
        display_name=(body.display_name or pending.display_name).strip(),
        organization=((body.organization or "").strip() or None) if body.role == "recruiter" else None,
        last_login_at=utcnow(),
    )
    db.add(user)
    db.flush()
    db.add(GoogleIdentity(user_id=user.id, subject=pending.subject))
    db.delete(pending)
    create_session(db, user, response, auth_method="google")
    audit(db, user, "google_account_registered", "user", user.id, role=user.role)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("This Google account or email has already been registered.", code="email_taken") from exc
    _clear_pending_cookie(response)
    return build_response(success=True, message="Account created", data=user_out(user), start_time=start_timer())
