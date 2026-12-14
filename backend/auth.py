"""
Authentication and authorization dependencies.

Authorization is enforced here, on the server. Hiding a frontend control is
not access control. Object ownership is checked in the routers by always
filtering on the authenticated user's id (never an id sent by the client);
another user's resource is reported as 404 so ids cannot be probed.
"""

from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

from fastapi import Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.core.exceptions import AuthenticationError, PermissionDeniedError, RateLimitError
from backend.core.security import hash_token, new_session_token, rate_limiter
from backend.db.models import AuditEvent, User, UserSession
from backend.db.session import get_db

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
CSRF_HEADER = "X-Requested-With"


def _aware(value: datetime) -> datetime:
    # SQLite returns naive datetimes; values are always written in UTC
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def create_session(db: Session, user: User, response: Response, auth_method: str = "password") -> None:
    token = new_session_token()
    now = datetime.now(timezone.utc)
    db.add(UserSession(token_hash=hash_token(token), user_id=user.id, auth_method=auth_method,
                       expires_at=now + timedelta(hours=settings.session_ttl_hours)))
    response.set_cookie(
        settings.session_cookie_name, token,
        max_age=settings.session_ttl_hours * 3600,
        httponly=True, secure=settings.session_cookie_secure, samesite="lax", path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(settings.session_cookie_name, path="/",
                           secure=settings.session_cookie_secure, httponly=True, samesite="lax")


def _session_from_request(request: Request, db: Session) -> Optional[UserSession]:
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        return None
    return db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token)))


def revoke_current_session(request: Request, db: Session) -> None:
    session = _session_from_request(request, db)
    if session and session.revoked_at is None:
        session.revoked_at = datetime.now(timezone.utc)


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    session = _session_from_request(request, db)
    if session is None:
        raise AuthenticationError()
    if session.revoked_at is not None:
        raise AuthenticationError("Your session has ended. Sign in again.", code="session_revoked")
    if _aware(session.expires_at) <= datetime.now(timezone.utc):
        raise AuthenticationError("Your session has expired. Sign in again.", code="session_expired")
    user = db.get(User, session.user_id)
    if user is None or user.status != "active":
        raise AuthenticationError("This account is not active.", code="account_inactive")
    return user


def require_role(*roles: str) -> Callable:
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise PermissionDeniedError(
                f"This feature is only available to {' or '.join(roles)} accounts.", code="wrong_role")
        return user
    return dependency


require_candidate = require_role("candidate")
require_recruiter = require_role("recruiter")


def rate_limit(name: str, limit_setting: str, per_user: bool = True) -> Callable:
    """Dependency factory: limit requests per user (or per client IP)."""
    def dependency(request: Request) -> None:
        identity = request.cookies.get(settings.session_cookie_name) if per_user else None
        key = f"{name}:{hash_token(identity) if identity else (request.client.host if request.client else 'unknown')}"
        if not rate_limiter.hit(key, getattr(settings, limit_setting)):
            raise RateLimitError()
    return dependency


def audit(db: Session, actor: Optional[User], action: str, resource_type: Optional[str] = None,
          resource_id: Optional[str] = None, **details) -> None:
    """Record a security-relevant action. Never pass resume text, passwords or tokens."""
    db.add(AuditEvent(actor_id=actor.id if actor else None, action=action,
                      resource_type=resource_type, resource_id=resource_id, details=details))
