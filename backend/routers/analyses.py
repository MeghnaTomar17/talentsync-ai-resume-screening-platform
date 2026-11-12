"""Candidate analysis history: create (from a stored resume version), list, read and delete."""

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.auth import audit, rate_limit, require_candidate
from backend.container import analysis_service
from backend.core.exceptions import MissingResourceError
from backend.core.responses import APIResponse, build_response, start_timer
from backend.db.models import Analysis, ExtractedSkill, Resume, ResumeVersion, User
from backend.db.session import get_db
from backend.models import AnalysisCreateRequest, AnalysisOut, AnalysisSummary
from backend.routers.resumes import get_owned_resume

router = APIRouter(prefix="/analyses", tags=["analyses"])


def _summary_fields(analysis: Analysis) -> dict:
    version = analysis.resume_version
    return dict(
        id=analysis.id, created_at=analysis.created_at, resume_id=version.resume_id,
        resume_name=version.resume.display_name, version_number=version.version_number,
        job_title=analysis.job_title, job_source=analysis.job_source, ats_score=analysis.ats_score,
        scoring_version=analysis.scoring_version, extractor_version=analysis.extractor_version,
        vocabulary_version=analysis.vocabulary_version,
    )


def analysis_out(analysis: Analysis) -> AnalysisOut:
    return AnalysisOut(**_summary_fields(analysis), job_description=analysis.job_description,
                       result=analysis.result)


def get_owned_analysis(db: Session, user: User, analysis_id: str) -> Analysis:
    analysis = db.scalar(
        select(Analysis)
        .options(joinedload(Analysis.resume_version).joinedload(ResumeVersion.resume))
        .where(Analysis.id == analysis_id, Analysis.owner_id == user.id))
    if analysis is None:
        raise MissingResourceError("Analysis not found", code="analysis_not_found")
    return analysis


@router.post("", response_model=APIResponse[AnalysisOut], status_code=201,
             dependencies=[Depends(rate_limit("analysis", "rate_limit_analysis_per_minute"))])
def create_analysis(body: AnalysisCreateRequest, user: User = Depends(require_candidate),
                    db: Session = Depends(get_db)):
    """
    Analyse a stored resume version (latest by default), optionally against
    a job description, and save the result. Stored analyses never change:
    a new resume version or new job description creates a new analysis.
    """
    start_time = start_timer()
    resume = get_owned_resume(db, user, body.resume_id)
    versions = {v.version_number: v for v in resume.versions}
    number = body.version_number or max(versions)
    version = versions.get(number)
    if version is None:
        raise MissingResourceError("Resume version not found", code="resume_version_not_found")

    payload = analysis_service.analyze(version.extracted_text, body.job_description, body.job_title)
    analysis = Analysis(
        owner_id=user.id, resume_version_id=version.id,
        job_title=(body.job_title or None) if payload["job_source"] == "provided" else
        (payload["best_match"] or {}).get("job_title"),
        job_description=body.job_description.strip() if payload["job_source"] == "provided" else None,
        job_source=payload["job_source"], ats_score=payload["ats_score"],
        semantic_score=payload["semantic_score"], skill_overlap_score=payload["skill_overlap_score"],
        quality_score=(payload["quality_report"] or {}).get("ats_score"),
        scoring_version=payload["scoring_version"], extractor_version=payload["extractor_version"],
        vocabulary_version=payload["vocabulary_version"], retrieval_method=payload["retrieval_method"],
        semantic_method=payload["semantic_method"], result=payload,
    )
    db.add(analysis)
    db.flush()
    for detail in payload["skill_details"]:
        db.add(ExtractedSkill(analysis_id=analysis.id, skill=detail["skill"], category=detail["category"],
                              method=detail["method"], section=detail["section"], evidence=detail["evidence"],
                              evidence_type=detail["evidence_type"]))
    audit(db, user, "analysis_created", "analysis", analysis.id, resume_id=resume.id, version=number)
    db.commit()  # one transaction: the analysis and its skills are saved together or not at all
    analysis = get_owned_analysis(db, user, analysis.id)
    return build_response(success=True, message="Analysis saved", data=analysis_out(analysis),
                          start_time=start_time)


@router.get("", response_model=APIResponse[List[AnalysisSummary]])
def list_analyses(resume_id: str = None, user: User = Depends(require_candidate),
                  db: Session = Depends(get_db)):
    """The user's analyses, newest first (optionally for one resume)."""
    start_time = start_timer()
    query = (select(Analysis)
             .options(joinedload(Analysis.resume_version).joinedload(ResumeVersion.resume))
             .where(Analysis.owner_id == user.id))
    if resume_id:
        query = query.join(ResumeVersion).join(Resume).where(Resume.id == resume_id)
    analyses = db.scalars(query.order_by(Analysis.created_at.desc())).unique().all()
    return build_response(success=True, message="Analyses",
                          data=[AnalysisSummary(**_summary_fields(a)) for a in analyses], start_time=start_time)


@router.get("/{analysis_id}", response_model=APIResponse[AnalysisOut])
def get_analysis(analysis_id: str, user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    start_time = start_timer()
    return build_response(success=True, message="Analysis",
                          data=analysis_out(get_owned_analysis(db, user, analysis_id)), start_time=start_time)


@router.delete("/{analysis_id}", response_model=APIResponse[None])
def delete_analysis(analysis_id: str, user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    start_time = start_timer()
    analysis = get_owned_analysis(db, user, analysis_id)
    db.delete(analysis)
    audit(db, user, "analysis_deleted", "analysis", analysis_id)
    db.commit()
    return build_response(success=True, message="Analysis deleted", start_time=start_time)
