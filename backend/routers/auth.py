"""Account registration, sign-in, sign-out, current user and account deletion."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auth import audit, clear_session_cookie, create_session, get_current_user, rate_limit, revoke_current_session
from backend.core.exceptions import AuthenticationError, ConflictError, InvalidInputError
from backend.core.logger import logger
from backend.core.responses import APIResponse, build_response, start_timer
from backend.core.security import burn_password_check, hash_password, needs_rehash, verify_password
from backend.db.models import Resume, ResumeVersion, User, UserSession
from backend.db.session import get_db
from backend.models import AccountDeleteRequest, LoginRequest, RegisterRequest, UserOut
from backend.storage import get_storage

router = APIRouter(prefix="/auth", tags=["auth"])

INVALID_LOGIN = "Invalid email or password."


def normalize_email(email: str) -> str:
    return email.strip().lower()


def user_out(user: User) -> UserOut:
    return UserOut(id=user.id, email=user.email, display_name=user.display_name, role=user.role,
                   organization=user.organization, created_at=user.created_at)


@router.post("/register", response_model=APIResponse[UserOut], status_code=201,
             dependencies=[Depends(rate_limit("register", "rate_limit_register_per_minute", per_user=False))])
def register(body: RegisterRequest, response: Response, db: Session = Depends(get_db)):
    """
    Create a candidate or recruiter account and sign in.

    Note: a duplicate email returns 409, which reveals that the address is
    registered. Without email verification there is no way to avoid this;
    the endpoint is rate-limited per client address.
    """
    start_time = start_timer()
    email = normalize_email(body.email)
    if len(set(body.password)) < 4:
        raise InvalidInputError("Choose a less repetitive password.", code="weak_password")
    if email.split("@")[0] and email.split("@")[0] in body.password.lower():
        raise InvalidInputError("The password must not contain your email name.", code="weak_password")
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise ConflictError("An account with this email already exists.", code="email_taken")

    user = User(email=email, password_hash=hash_password(body.password), role=body.role,
                display_name=body.display_name,
                organization=((body.organization or "").strip() or None) if body.role == "recruiter" else None,
                last_login_at=datetime.now(timezone.utc))
    db.add(user)
    db.flush()
    create_session(db, user, response)
    audit(db, user, "account_registered", "user", user.id, role=user.role)
    db.commit()
    logger.info("account_registered role=%s", user.role)
    return build_response(success=True, message="Account created", data=user_out(user), start_time=start_time)


@router.post("/login", response_model=APIResponse[UserOut],
             dependencies=[Depends(rate_limit("login", "rate_limit_login_per_minute", per_user=False))])
def login(body: LoginRequest, response: Response, db: Session = Depends(get_db)):
    """Sign in. The same message is returned for an unknown email and a wrong password."""
    start_time = start_timer()
    user = db.scalar(select(User).where(User.email == normalize_email(body.email)))
    if user is None:
        burn_password_check(body.password)
        raise AuthenticationError(INVALID_LOGIN, code="invalid_credentials")
    if not verify_password(user.password_hash, body.password):
        audit(db, user, "login_failed", "user", user.id)
        db.commit()
        raise AuthenticationError(INVALID_LOGIN, code="invalid_credentials")
    if user.status != "active":
        raise AuthenticationError("This account is not active.", code="account_inactive")
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
    user.last_login_at = datetime.now(timezone.utc)
    create_session(db, user, response)
    audit(db, user, "login", "user", user.id)
    db.commit()
    return build_response(success=True, message="Signed in", data=user_out(user), start_time=start_time)


@router.post("/logout", response_model=APIResponse[None])
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    """Revoke the current session (if any) and clear the cookie. Always succeeds."""
    start_time = start_timer()
    revoke_current_session(request, db)
    db.commit()
    clear_session_cookie(response)
    return build_response(success=True, message="Signed out", start_time=start_time)


@router.get("/me", response_model=APIResponse[UserOut])
def me(user: User = Depends(get_current_user)):
    start_time = start_timer()
    return build_response(success=True, message="Current user", data=user_out(user), start_time=start_time)


@router.post("/logout_all", response_model=APIResponse[None])
def logout_all(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Revoke every session of the current user (all devices)."""
    start_time = start_timer()
    now = datetime.now(timezone.utc)
    for session in db.scalars(select(UserSession).where(UserSession.user_id == user.id,
                                                        UserSession.revoked_at.is_(None))):
        session.revoked_at = now
    audit(db, user, "logout_all", "user", user.id)
    db.commit()
    clear_session_cookie(response)
    return build_response(success=True, message="Signed out on all devices", start_time=start_time)


@router.delete("/me", response_model=APIResponse[None])
def delete_account(body: AccountDeleteRequest, response: Response,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Permanently delete the account and all of its data: resumes, stored
    files, analyses, consent records and sessions. Audit events keep only
    the action with the actor removed.
    """
    start_time = start_timer()
    if not verify_password(user.password_hash, body.password):
        raise AuthenticationError("The password is not correct.", code="invalid_credentials")
    storage = get_storage()
    keys = list(db.scalars(
        select(ResumeVersion.storage_key).join(Resume).where(Resume.owner_id == user.id)))
    user_id = user.id
    audit(db, None, "account_deleted", "user", user_id)
    db.delete(user)
    db.commit()
    for key in keys:
        storage.delete(key)
    clear_session_cookie(response)
    logger.info("account_deleted files_removed=%s", len(keys))
    return build_response(success=True, message="Account and data deleted", start_time=start_time)
