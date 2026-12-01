"""
Purpose-specific consent for sending resume data to Google Gemini, and the
consent-gated AI endpoints.

Consent is enforced here on the server: without a current "granted" record
for the purpose, no resume data is sent and the provider is not called.
"""

from datetime import datetime, timedelta, timezone
from typing import List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auth import audit, rate_limit, require_candidate
from backend.container import feedback_service, roadmap_service
from backend.core.config import settings
from backend.core.exceptions import InvalidInputError, MissingResourceError, PermissionDeniedError, RateLimitError
from backend.core.responses import APIResponse, build_response, start_timer
from backend.db.models import CONSENT_PURPOSES, AuditEvent, ConsentRecord, SavedAiArtifact, User, utcnow
from backend.db.session import get_db
from backend.models import (
    AiFeedbackRequest, AiRoadmapRequest, CareerRoadmapResponse, ConsentRecordOut, ConsentState, ConsentUpdate,
    ChecklistProgressUpdate, MilestoneProgressUpdate, ResumeFeedbackResponse,
)

router = APIRouter(tags=["consent"])

PURPOSE_TEXT = {
    "gemini_resume_feedback": (
        "Resume Coach: to generate optional suggestions for improving your resume, TalentSync sends the text of "
        "the selected resume version to Google Gemini, after removing email addresses, phone numbers and links."
    ),
    "gemini_career_roadmap": (
        "Career Roadmap: to generate an optional learning plan, TalentSync sends your detected skills, your skill "
        "gaps for the selected job, the target role and anything you type into the roadmap form to Google Gemini."
    ),
}

# Shown in the consent dialog so the user knows exactly what leaves TalentSync (spec 7.1)
DATA_SENT = {
    "gemini_resume_feedback": [
        "Resume text of the selected version (email addresses, phone numbers and links removed; your name and the "
        "rest of the text may remain)",
        "Skills detected by TalentSync and skills the target job mentions but the resume does not show",
        "The target job title (or the start of the job description you supplied)",
    ],
    "gemini_career_roadmap": [
        "Skills detected in the selected analysis",
        "Skill gaps for that analysis's job",
        "Target role, and the experience level and learning goals you choose to enter",
    ],
}
DATA_NOT_SENT = {
    "gemini_resume_feedback": ["Your email address, password or account details", "Your scores", "Other resumes"],
    "gemini_career_roadmap": ["Your resume text", "Your email address or account details", "Your scores"],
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
    granted = has_consent(db, user.id, purpose)
    return ConsentState(
        purpose=purpose, provider="google_gemini", granted=granted,
        needs_review=bool(record and record.decision == "granted" and not granted),
        data_sent=DATA_SENT[purpose], data_not_sent=DATA_NOT_SENT[purpose],
        policy_version=record.policy_version if record else None,
        current_policy_version=settings.consent_policy_version,
        decided_at=record.created_at if record else None, description=PURPOSE_TEXT[purpose],
    )


@router.get("/consents", response_model=APIResponse[List[ConsentState]])
def list_consents(user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    start_time = start_timer()
    return build_response(success=True, message="Consent settings",
                          data=[_state(db, user, p) for p in CONSENT_PURPOSES], start_time=start_time)


@router.get("/consents/history", response_model=APIResponse[List[ConsentRecordOut]])
def consent_history(user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    """Every consent decision of the user, newest first (the log is append-only)."""
    start_time = start_timer()
    records = db.scalars(select(ConsentRecord).where(ConsentRecord.user_id == user.id)
                         .order_by(ConsentRecord.created_at.desc(), ConsentRecord.id.desc())).all()
    data = [ConsentRecordOut(purpose=r.purpose, provider=r.provider, decision=r.decision,
                             policy_version=r.policy_version, created_at=r.created_at) for r in records]
    return build_response(success=True, message="Consent history", data=data, start_time=start_time)


AI_ACTIONS = ("gemini_feedback_requested", "gemini_roadmap_requested")


def enforce_daily_ai_limit(db: Session, user: User) -> None:
    """Usage control: at most AI_DAILY_LIMIT_PER_USER provider requests per user in 24 hours."""
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    used = db.scalar(select(func.count()).select_from(AuditEvent).where(
        AuditEvent.actor_id == user.id, AuditEvent.action.in_(AI_ACTIONS), AuditEvent.created_at >= since))
    if used >= settings.ai_daily_limit_per_user:
        raise RateLimitError(f"You have used the optional AI features {used} times in the last 24 hours. "
                             "Try again tomorrow; your analysis is unaffected.", code="ai_daily_limit")


def record_ai_request(db: Session, user: User, action: str, analysis_id: Optional[str], outcome: str) -> None:
    """Counted for the daily limit whether or not the provider succeeded (it was contacted either way)."""
    audit(db, user, action, "analysis", analysis_id, outcome=outcome)
    db.commit()


def _artifact_response(record: SavedAiArtifact, kind: str) -> dict:
    """Build API response from a saved generation and derive progress from persisted IDs."""
    payload = dict(record.payload)
    payload.update(id=record.id, analysis_id=record.analysis_id,
                   created_at=record.created_at, updated_at=record.updated_at)
    progress_state = record.progress or {}
    checklist = progress_state.get("checklist", {})
    milestones = progress_state.get("milestones", {})
    if kind == "roadmap":
        steps = (payload.get("structured") or {}).get("steps", [])
        total_items = sum(len(step.get("checklist_items", [])) for step in steps)
        completed_items = sum(bool(checklist.get(item["id"])) for step in steps
                              for item in step.get("checklist_items", []))
        complete_count = 0
        for step in steps:
            items = step.get("checklist_items", [])
            complete_count += bool(all(checklist.get(item["id"], False) for item in items)) if items else bool(
                milestones.get(step["milestone_id"], False))
        total_milestones = len(steps)
        percentage = round(100 * complete_count / total_milestones) if total_milestones else 0
        payload["progress"] = {
            "percent": percentage, "completed_milestones": int(complete_count),
            "total_milestones": total_milestones, "completed_items": completed_items,
            "total_items": total_items, "revision": progress_state.get("revision", 0),
        }
        for step in steps:
            items = step.get("checklist_items", [])
            step["completed"] = (all(checklist.get(item["id"], False) for item in items)
                                 if items else bool(milestones.get(step["milestone_id"], False)))
            for item in items:
                item["completed"] = bool(checklist.get(item["id"], False))
    else:
        items = payload.get("recommendation_items", [])
        completed = sum(bool(checklist.get(item["id"])) for item in items)
        payload["progress"] = {
            "percent": round(100 * completed / len(items)) if items else 0,
            "completed_items": completed, "total_items": len(items),
            "revision": progress_state.get("revision", 0),
        }
        for item in items:
            item["completed"] = bool(checklist.get(item["id"], False))
    return payload


def _owned_artifact(db: Session, user: User, artifact_id: str, kind: str) -> SavedAiArtifact:
    record = db.scalar(select(SavedAiArtifact).where(
        SavedAiArtifact.id == artifact_id, SavedAiArtifact.owner_id == user.id,
        SavedAiArtifact.kind == kind,
    ).with_for_update())
    if record is None:
        raise MissingResourceError("Saved AI result not found", code="ai_result_not_found")
    return record


def _save_progress(db: Session, record: SavedAiArtifact, key: str, completed: bool) -> None:
    progress = dict(record.progress or {})
    checklist = dict(progress.get("checklist", {}))
    checklist[key] = completed
    progress["checklist"] = checklist
    progress["revision"] = int(progress.get("revision", 0)) + 1
    record.progress = progress
    record.updated_at = utcnow()
    db.commit()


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
    require_consent(db, user, "gemini_resume_feedback")  # checked before any resume data is read or sent
    enforce_daily_ai_limit(db, user)
    result = analysis.result
    target = analysis.job_title or (result.get("best_match") or {}).get("job_title")
    try:
        feedback = feedback_service.generate_feedback(
            analysis.resume_version.extracted_text, result.get("extracted_skills", []), target,
            analysis.job_description, missing_skills=result.get("missing_skills", []))
    except Exception as exc:
        record_ai_request(db, user, "gemini_feedback_requested", analysis.id, getattr(exc, "code", "error"))
        raise
    response_data = ResumeFeedbackResponse(**feedback).model_dump(mode="json")
    recommendation_items = []
    structured = response_data.get("structured") or {}
    for text in structured.get("top_suggestions", []):
        recommendation_items.append({"id": str(uuid4()), "text": text, "source": "summary"})
    for section in structured.get("sections", []):
        for text in section.get("suggestions", []):
            recommendation_items.append({"id": str(uuid4()), "text": text, "source": section.get("area")})
    response_data["recommendation_items"] = recommendation_items
    record = SavedAiArtifact(
        owner_id=user.id, analysis_id=analysis.id, kind="resume_feedback", payload=response_data,
        progress={"checklist": {item["id"]: False for item in recommendation_items}, "revision": 0},
        schema_version=feedback.get("prompt_version", "coach-unknown"), model=settings.gemini_model,
    )
    db.add(record)
    record_ai_request(db, user, "gemini_feedback_requested", analysis.id, "ok")
    db.commit()
    db.refresh(record)
    return build_response(success=True, message="Feedback generated",
                          data=ResumeFeedbackResponse(**_artifact_response(record, "resume_feedback")),
                          start_time=start_time)


@router.post("/ai/career_roadmap", response_model=APIResponse[CareerRoadmapResponse], dependencies=[_AI_LIMIT])
def ai_career_roadmap(body: AiRoadmapRequest, user: User = Depends(require_candidate),
                      db: Session = Depends(get_db)):
    """Gemini career roadmap from a stored analysis's skills (consent required)."""
    from backend.routers.analyses import get_owned_analysis
    start_time = start_timer()
    analysis = get_owned_analysis(db, user, body.analysis_id)
    require_consent(db, user, "gemini_career_roadmap")
    enforce_daily_ai_limit(db, user)
    result = analysis.result
    target = (body.target_role or user.target_role or analysis.job_title
              or (result.get("best_match") or {}).get("job_title"))
    try:
        roadmap = roadmap_service.generate_roadmap(
            result.get("extracted_skills", []), result.get("missing_skills", []), target,
            experience_level=body.experience_level, learning_goals=body.learning_goals)
    except Exception as exc:
        record_ai_request(db, user, "gemini_roadmap_requested", analysis.id, getattr(exc, "code", "error"))
        raise
    response_data = CareerRoadmapResponse(**roadmap).model_dump(mode="json")
    checklist = {}
    for step in (response_data.get("structured") or {}).get("steps", []):
        step["milestone_id"] = str(uuid4())
        step["checklist_items"] = [{"id": str(uuid4()), "label": label}
                                   for label in step.get("completion_criteria", [])]
        checklist.update({item["id"]: False for item in step["checklist_items"]})
    record = SavedAiArtifact(
        owner_id=user.id, analysis_id=analysis.id, kind="roadmap", payload=response_data,
        progress={"checklist": checklist, "milestones": {}, "revision": 0},
        schema_version=roadmap.get("prompt_version", "roadmap-unknown"), model=settings.gemini_model,
    )
    db.add(record)
    record_ai_request(db, user, "gemini_roadmap_requested", analysis.id, "ok")
    db.commit()
    db.refresh(record)
    return build_response(success=True, message="Roadmap generated",
                          data=CareerRoadmapResponse(**_artifact_response(record, "roadmap")),
                          start_time=start_time)


@router.get("/ai/career_roadmaps", response_model=APIResponse[List[CareerRoadmapResponse]])
def list_saved_roadmaps(user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    records = db.scalars(select(SavedAiArtifact).where(
        SavedAiArtifact.owner_id == user.id, SavedAiArtifact.kind == "roadmap"
    ).order_by(SavedAiArtifact.created_at.desc())).all()
    return build_response(success=True, message="Saved roadmaps",
                          data=[CareerRoadmapResponse(**_artifact_response(r, "roadmap")) for r in records],
                          start_time=start_timer())


@router.get("/ai/career_roadmaps/latest", response_model=APIResponse[CareerRoadmapResponse])
def latest_saved_roadmap(analysis_id: str, user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    from backend.routers.analyses import get_owned_analysis
    get_owned_analysis(db, user, analysis_id)
    record = db.scalar(select(SavedAiArtifact).where(
        SavedAiArtifact.owner_id == user.id, SavedAiArtifact.analysis_id == analysis_id,
        SavedAiArtifact.kind == "roadmap").order_by(SavedAiArtifact.created_at.desc()).limit(1))
    if record is None:
        raise MissingResourceError("Saved roadmap not found", code="ai_result_not_found")
    return build_response(success=True, message="Saved roadmap",
                          data=CareerRoadmapResponse(**_artifact_response(record, "roadmap")),
                          start_time=start_timer())


@router.get("/ai/career_roadmaps/{roadmap_id}", response_model=APIResponse[CareerRoadmapResponse])
def get_saved_roadmap(roadmap_id: str, user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    record = _owned_artifact(db, user, roadmap_id, "roadmap")
    return build_response(success=True, message="Saved roadmap",
                          data=CareerRoadmapResponse(**_artifact_response(record, "roadmap")),
                          start_time=start_timer())


@router.patch("/ai/career_roadmaps/{roadmap_id}/checklist/{item_id}",
              response_model=APIResponse[CareerRoadmapResponse])
def update_roadmap_checklist(roadmap_id: str, item_id: str, body: ChecklistProgressUpdate,
                             user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    record = _owned_artifact(db, user, roadmap_id, "roadmap")
    allowed = {item["id"] for step in record.payload.get("structured", {}).get("steps", [])
               for item in step.get("checklist_items", [])}
    if item_id not in allowed:
        raise MissingResourceError("Checklist item not found", code="checklist_item_not_found")
    _save_progress(db, record, item_id, body.completed)
    return build_response(success=True, message="Progress saved",
                          data=CareerRoadmapResponse(**_artifact_response(record, "roadmap")),
                          start_time=start_timer())


@router.patch("/ai/career_roadmaps/{roadmap_id}/milestones/{milestone_id}",
              response_model=APIResponse[CareerRoadmapResponse])
def update_roadmap_milestone(roadmap_id: str, milestone_id: str, body: MilestoneProgressUpdate,
                             user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    record = _owned_artifact(db, user, roadmap_id, "roadmap")
    steps = record.payload.get("structured", {}).get("steps", [])
    step = next((s for s in steps if s.get("milestone_id") == milestone_id), None)
    if step is None:
        raise MissingResourceError("Milestone not found", code="milestone_not_found")
    progress = dict(record.progress or {})
    checklist = dict(progress.get("checklist", {}))
    milestones = dict(progress.get("milestones", {}))
    items = step.get("checklist_items", [])
    if items:
        for item in items:
            checklist[item["id"]] = body.completed
        progress["checklist"] = checklist
    else:
        milestones[milestone_id] = body.completed
        progress["milestones"] = milestones
    progress["revision"] = int(progress.get("revision", 0)) + 1
    record.progress = progress
    record.updated_at = utcnow()
    db.commit()
    return build_response(success=True, message="Milestone progress saved",
                          data=CareerRoadmapResponse(**_artifact_response(record, "roadmap")),
                          start_time=start_timer())


@router.delete("/ai/career_roadmaps/{roadmap_id}", response_model=APIResponse[None])
def delete_saved_roadmap(roadmap_id: str, user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    record = _owned_artifact(db, user, roadmap_id, "roadmap")
    db.delete(record)
    db.commit()
    return build_response(success=True, message="Roadmap deleted", start_time=start_timer())


@router.get("/ai/resume_feedback/history", response_model=APIResponse[List[ResumeFeedbackResponse]])
def list_saved_feedback(analysis_id: str, user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    from backend.routers.analyses import get_owned_analysis
    get_owned_analysis(db, user, analysis_id)
    records = db.scalars(select(SavedAiArtifact).where(
        SavedAiArtifact.owner_id == user.id, SavedAiArtifact.analysis_id == analysis_id,
        SavedAiArtifact.kind == "resume_feedback").order_by(SavedAiArtifact.created_at.desc())).all()
    return build_response(success=True, message="Saved feedback",
                          data=[ResumeFeedbackResponse(**_artifact_response(r, "resume_feedback")) for r in records],
                          start_time=start_timer())


@router.get("/ai/resume_feedback/saved/{analysis_id}", response_model=APIResponse[ResumeFeedbackResponse])
def latest_saved_feedback(analysis_id: str, user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    from backend.routers.analyses import get_owned_analysis
    get_owned_analysis(db, user, analysis_id)
    record = db.scalar(select(SavedAiArtifact).where(
        SavedAiArtifact.owner_id == user.id, SavedAiArtifact.analysis_id == analysis_id,
        SavedAiArtifact.kind == "resume_feedback").order_by(SavedAiArtifact.created_at.desc()).limit(1))
    if record is None:
        raise MissingResourceError("Saved feedback not found", code="ai_result_not_found")
    return build_response(success=True, message="Saved feedback",
                          data=ResumeFeedbackResponse(**_artifact_response(record, "resume_feedback")),
                          start_time=start_timer())


@router.patch("/ai/resume_feedback/saved/{artifact_id}/recommendations/{item_id}",
              response_model=APIResponse[ResumeFeedbackResponse])
def update_feedback_recommendation(artifact_id: str, item_id: str, body: ChecklistProgressUpdate,
                                   user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    record = _owned_artifact(db, user, artifact_id, "resume_feedback")
    allowed = {item["id"] for item in record.payload.get("recommendation_items", [])}
    if item_id not in allowed:
        raise MissingResourceError("Recommendation not found", code="recommendation_not_found")
    _save_progress(db, record, item_id, body.completed)
    return build_response(success=True, message="Recommendation progress saved",
                          data=ResumeFeedbackResponse(**_artifact_response(record, "resume_feedback")),
                          start_time=start_timer())
