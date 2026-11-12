"""
Purpose-specific consent for sending resume data to Google Gemini, and the
consent-gated AI endpoints.

Consent is enforced here on the server: without a current "granted" record
for the purpose, no resume data is sent and the provider is not called.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.auth import audit, rate_limit, require_candidate
from backend.container import feedback_service, roadmap_service
from backend.core.config import settings
from backend.core.exceptions import InvalidInputError, MissingResourceError, PermissionDeniedError
from backend.core.responses import APIResponse, build_response, start_timer
from backend.db.models import CONSENT_PURPOSES, ConsentRecord, User
from backend.db.session import get_db
from backend.models import (
    AiFeedbackRequest, AiRoadmapRequest, CareerRoadmapResponse, ConsentState, ConsentUpdate,
    ResumeFeedbackResponse,
)

router = APIRouter(tags=["consent"])

PURPOSE_TEXT = {
    "gemini_resume_feedback": (
        "Resume Coach: your resume text, extracted skills, missing skills and the target job title or "
        "description are sent to Google Gemini to generate improvement suggestions."
    ),
    "gemini_career_roadmap": (
        "Career Roadmap: your extracted skills, missing skills and target role (not your full resume text) "
        "are sent to Google Gemini to generate a learning roadmap."
    ),
}


def latest_consent(db: Session, user_id: str, purpose: str) -> Optional[ConsentRecord]:
    return db.scalar(select(ConsentRecord)
                     .where(ConsentRecord.user_id == user_id, ConsentRecord.purpose == purpose)
                     .order_by(ConsentRecord.created_at.desc(), ConsentRecord.id.desc()).limit(1))


def has_consent(db: Session, user_id: str, purpose: str) -> bool:
    """Granted, and for the current version of the data-use notice."""
    record = latest_consent(db, user_id, purpose)
    return bool(record and record.decision == "granted"
                and record.policy_version == settings.consent_policy_version)


def require_consent(db: Session, user: User, purpose: str) -> None:
    if not has_consent(db, user.id, purpose):
        raise PermissionDeniedError(
            "This optional AI feature sends your data to Google Gemini and needs your consent first. "
            "Your resume analysis works without it.", code="consent_required")


def _state(db: Session, user: User, purpose: str) -> ConsentState:
    record = latest_consent(db, user.id, purpose)
    return ConsentState(
        purpose=purpose, provider="google_gemini", granted=has_consent(db, user.id, purpose),
        policy_version=record.policy_version if record else None,
        current_policy_version=settings.consent_policy_version,
        decided_at=record.created_at if record else None, description=PURPOSE_TEXT[purpose],
    )


@router.get("/consents", response_model=APIResponse[List[ConsentState]])
def list_consents(user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    start_time = start_timer()
    return build_response(success=True, message="Consent settings",
                          data=[_state(db, user, p) for p in CONSENT_PURPOSES], start_time=start_time)


@router.put("/consents/{purpose}", response_model=APIResponse[ConsentState])
def update_consent(purpose: str, body: ConsentUpdate, user: User = Depends(require_candidate),
                   db: Session = Depends(get_db)):
    """
    Grant or withdraw consent for one purpose. Every decision is kept
    (append-only); withdrawal blocks future requests only. Data already sent
    to the provider is handled under the provider's terms; TalentSync cannot
    delete it from Google.
    """
    start_time = start_timer()
    if purpose not in CONSENT_PURPOSES:
        raise MissingResourceError("Unknown consent purpose", code="unknown_purpose")
    if body.granted and body.policy_version != settings.consent_policy_version:
        raise InvalidInputError("The data-use notice has changed. Review it again before agreeing.",
                                code="stale_policy_version")
    db.add(ConsentRecord(user_id=user.id, purpose=purpose, provider="google_gemini",
                         decision="granted" if body.granted else "withdrawn",
                         policy_version=body.policy_version))
    audit(db, user, "consent_granted" if body.granted else "consent_withdrawn", "consent", None, purpose=purpose)
    db.commit()
    return build_response(success=True, message="Consent updated", data=_state(db, user, purpose),
                          start_time=start_time)


_AI_LIMIT = Depends(rate_limit("ai", "rate_limit_ai_per_minute"))


@router.post("/ai/resume_feedback", response_model=APIResponse[ResumeFeedbackResponse], dependencies=[_AI_LIMIT])
def ai_resume_feedback(body: AiFeedbackRequest, user: User = Depends(require_candidate),
                       db: Session = Depends(get_db)):
    """Gemini resume feedback for one of the user's stored analyses (consent required)."""
    from backend.routers.analyses import get_owned_analysis
    start_time = start_timer()
    analysis = get_owned_analysis(db, user, body.analysis_id)
    require_consent(db, user, "gemini_resume_feedback")
    result = analysis.result
    target = analysis.job_title or (result.get("best_match") or {}).get("job_title")
    feedback = feedback_service.generate_feedback(
        analysis.resume_version.extracted_text, result.get("extracted_skills", []), target,
        analysis.job_description, missing_skills=result.get("missing_skills", []))
    audit(db, user, "gemini_feedback_requested", "analysis", analysis.id)
    db.commit()
    return build_response(success=True, message="Feedback generated",
                          data=ResumeFeedbackResponse(**feedback), start_time=start_time)


@router.post("/ai/career_roadmap", response_model=APIResponse[CareerRoadmapResponse], dependencies=[_AI_LIMIT])
def ai_career_roadmap(body: AiRoadmapRequest, user: User = Depends(require_candidate),
                      db: Session = Depends(get_db)):
    """Gemini career roadmap from a stored analysis's skills (consent required)."""
    from backend.routers.analyses import get_owned_analysis
    start_time = start_timer()
    analysis = get_owned_analysis(db, user, body.analysis_id)
    require_consent(db, user, "gemini_career_roadmap")
    result = analysis.result
    target = body.target_role or analysis.job_title or (result.get("best_match") or {}).get("job_title")
    roadmap = roadmap_service.generate_roadmap(result.get("extracted_skills", []),
                                               result.get("missing_skills", []), target)
    audit(db, user, "gemini_roadmap_requested", "analysis", analysis.id)
    db.commit()
    return build_response(success=True, message="Roadmap generated",
                          data=CareerRoadmapResponse(**roadmap), start_time=start_time)
