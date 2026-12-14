"""Account registration, sign-in, sign-out, current user and account deletion."""

from datetime import datetime, timezone

import json

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auth import (
    _aware, _session_from_request, audit, clear_session_cookie, create_session, get_current_user, rate_limit,
    revoke_current_session,
)
from backend.core.config import settings
from backend.core.exceptions import AuthenticationError, ConflictError, InvalidInputError, RateLimitError
from backend.core.logger import logger
from backend.core.responses import APIResponse, build_response, start_timer
from backend.core.security import (
    burn_password_check, hash_password, hash_token, needs_rehash, rate_limiter, verify_password,
)
from backend.db.models import Analysis, ConsentRecord, Job, Resume, ResumeVersion, ScreeningCandidate, User, UserSession
from backend.db.session import get_db
from backend.models import AccountDeleteRequest, LoginRequest, PasswordChange, ProfileUpdate, RegisterRequest, UserOut
from backend.storage import get_storage

router = APIRouter(prefix="/auth", tags=["auth"])

INVALID_LOGIN = "Invalid email or password."


def normalize_email(email: str) -> str:
    return email.strip().lower()


def user_out(user: User) -> UserOut:
    return UserOut(id=user.id, email=user.email, display_name=user.display_name, role=user.role,
                   organization=user.organization, target_role=user.target_role, created_at=user.created_at,
                   has_password=bool(user.password_hash), google_linked=bool(user.google_identity))


def check_password_strength(email: str, password: str) -> None:
    if len(set(password)) < 4:
        raise InvalidInputError("Choose a less repetitive password.", code="weak_password")
    local = email.split("@")[0]
    if local and local in password.lower():
        raise InvalidInputError("The password must not contain your email name.", code="weak_password")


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
    check_password_strength(email, body.password)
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
    email = normalize_email(body.email)
    # Per-account limit on top of the per-address one, so guessing one
    # account's password from many addresses is slowed down too. Applied to
    # unknown emails as well, so the response does not reveal which exist.
    if not rate_limiter.hit(f"login_account:{hash_token(email)}",
                            settings.rate_limit_login_per_account, window=900):
        raise RateLimitError("Too many sign-in attempts for this account. Wait 15 minutes and try again.",
                             code="rate_limited")
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        burn_password_check(body.password)
        raise AuthenticationError(INVALID_LOGIN, code="invalid_credentials")
    if not user.password_hash or not verify_password(user.password_hash, body.password):
        audit(db, user, "login_failed", "user", user.id)
        db.commit()
        raise AuthenticationError(INVALID_LOGIN, code="invalid_credentials")
    if user.status != "active":
        raise AuthenticationError("This account is not active.", code="account_inactive")
    if user.password_hash and needs_rehash(user.password_hash):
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


@router.patch("/me", response_model=APIResponse[UserOut])
def update_profile(body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Update the profile. Organization applies to recruiters and target role to
    candidates; sending the other role's field is rejected. Email and role
    cannot be changed here.
    """
    start_time = start_timer()
    if body.organization is not None and user.role != "recruiter":
        raise InvalidInputError("Organization is only available for recruiter accounts.", code="field_not_allowed")
    if body.target_role is not None and user.role != "candidate":
        raise InvalidInputError("Target role is only available for candidate accounts.", code="field_not_allowed")
    changed = []
    if body.display_name is not None:
        user.display_name = body.display_name
        changed.append("display_name")
    if body.organization is not None:
        user.organization = body.organization.strip() or None
        changed.append("organization")
    if body.target_role is not None:
        user.target_role = body.target_role.strip() or None
        changed.append("target_role")
    audit(db, user, "profile_updated", "user", user.id, fields=changed)
    db.commit()
    return build_response(success=True, message="Profile updated", data=user_out(user), start_time=start_time)


@router.post("/password", response_model=APIResponse[None],
             dependencies=[Depends(rate_limit("login", "rate_limit_login_per_minute"))])
def change_password(body: PasswordChange, request: Request, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    """Change the password. Every other session of the account is signed out; this one stays."""
    start_time = start_timer()
    if not user.password_hash or not verify_password(user.password_hash, body.current_password):
        audit(db, user, "password_change_failed", "user", user.id)
        db.commit()
        raise AuthenticationError("This account does not have a password sign-in.", code="password_auth_unavailable")
    check_password_strength(user.email, body.new_password)
    user.password_hash = hash_password(body.new_password)
    current = _session_from_request(request, db)
    now = datetime.now(timezone.utc)
    for session in db.scalars(select(UserSession).where(UserSession.user_id == user.id,
                                                        UserSession.revoked_at.is_(None))):
        if current is None or session.id != current.id:
            session.revoked_at = now
    audit(db, user, "password_changed", "user", user.id)
    db.commit()
    return build_response(success=True, message="Password changed. Other devices were signed out.",
                          start_time=start_time)


@router.get("/me/export")
def export_my_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Download a JSON copy of the account's data: profile, resumes with
    versions and extracted text, analyses and the consent log (candidates);
    jobs with screening scores but without resume text (recruiters).
    Original PDF files are downloaded per version from the resume library.
    """
    resumes = db.scalars(select(Resume).where(Resume.owner_id == user.id).order_by(Resume.created_at)).all()
    analyses = db.scalars(select(Analysis).where(Analysis.owner_id == user.id).order_by(Analysis.created_at)).all()
    consents = db.scalars(select(ConsentRecord).where(ConsentRecord.user_id == user.id)
                          .order_by(ConsentRecord.created_at)).all()
    payload = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "profile": user_out(user).model_dump(mode="json"),
        "resumes": [{
            "id": r.id, "display_name": r.display_name, "created_at": r.created_at.isoformat(),
            "versions": [{
                "version_number": v.version_number, "original_filename": v.original_filename,
                "file_size": v.file_size, "content_hash": v.content_hash, "parse_status": v.parse_status,
                "parser_version": v.parser_version, "created_at": v.created_at.isoformat(),
                "extraction_metadata": v.extraction_metadata, "extracted_text": v.extracted_text,
            } for v in r.versions],
        } for r in resumes],
        "analyses": [{
            "id": a.id, "created_at": a.created_at.isoformat(), "resume_version_id": a.resume_version_id,
            "job_title": a.job_title, "job_description": a.job_description, "job_source": a.job_source,
            "scoring_version": a.scoring_version, "extractor_version": a.extractor_version,
            "vocabulary_version": a.vocabulary_version, "result": a.result,
        } for a in analyses],
        "jobs": [{
            "id": j.id, "title": j.title, "organization": j.organization, "description": j.description,
            "required_skills": j.required_skills, "preferred_skills": j.preferred_skills, "status": j.status,
            "created_at": j.created_at.isoformat(),
            "candidates": [{
                "label": c.label, "parse_status": c.parse_status, "error_code": c.error_code,
                "ats_score": c.ats_score, "semantic_score": c.semantic_score,
                "skill_overlap_score": c.skill_overlap_score, "quality_score": c.quality_score,
                "scoring_version": c.scoring_version, "created_at": c.created_at.isoformat(),
            } for c in db.scalars(select(ScreeningCandidate).where(ScreeningCandidate.job_id == j.id))],
        } for j in db.scalars(select(Job).where(Job.owner_id == user.id).order_by(Job.created_at))],
        "consent_records": [{
            "purpose": c.purpose, "provider": c.provider, "decision": c.decision,
            "policy_version": c.policy_version, "created_at": c.created_at.isoformat(),
        } for c in consents],
    }
    audit(db, user, "data_exported", "user", user.id)
    db.commit()
    return Response(json.dumps(payload, indent=2, default=str), media_type="application/json", headers={
        "Content-Disposition": 'attachment; filename="talentsync-my-data.json"',
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    })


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
def delete_account(body: AccountDeleteRequest, request: Request, response: Response,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Permanently delete the account and all of its data: resumes, stored
    files, analyses, consent records and sessions; for recruiters also jobs,
    screening batches, uploaded candidate resumes and their scores. Audit events keep only
    the action with the actor removed.
    """
    start_time = start_timer()
    if user.password_hash:
        if not body.password or not verify_password(user.password_hash, body.password):
            raise AuthenticationError("The password is not correct.", code="invalid_credentials")
    else:
        session = _session_from_request(request, db)
        if (session is None or session.auth_method != "google"
                or datetime.now(timezone.utc) - _aware(session.created_at) > timedelta(minutes=5)):
            raise AuthenticationError(
                "Sign in with Google again, then retry account deletion within five minutes.",
                code="recent_google_signin_required",
            )
    storage = get_storage()
    keys = list(db.scalars(
        select(ResumeVersion.storage_key).join(Resume).where(Resume.owner_id == user.id)))
    keys += [k for k in db.scalars(select(ScreeningCandidate.storage_key)
                                   .where(ScreeningCandidate.owner_id == user.id)) if k]
    user_id = user.id
    audit(db, None, "account_deleted", "user", user_id)
    db.delete(user)
    db.commit()
    for key in keys:
        storage.delete(key)
    clear_session_cookie(response)
    logger.info("account_deleted files_removed=%s", len(keys))
    return build_response(success=True, message="Account and data deleted", start_time=start_time)
