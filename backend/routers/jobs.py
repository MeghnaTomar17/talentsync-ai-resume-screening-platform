"""
Recruiter workspace: jobs, batch resume screening, ranking, candidate
detail, comparison, analytics and CSV export.

Every query filters on the authenticated recruiter's id; another
recruiter's job or candidate is reported as 404. Candidates cannot use
these routes (403 by role). Screening copies are the recruiter's own
uploads and are never linked to candidate accounts.
"""

import csv
import io
import statistics
from collections import Counter
from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, File, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auth import audit, rate_limit, require_recruiter
from backend.container import analysis_service, read_upload, resume_service, skill_service
from backend.core.config import settings
from backend.core.exceptions import ConflictError, InvalidInputError, MissingResourceError, TalentSyncError
from backend.core.logger import logger
from backend.core.responses import APIResponse, build_response, start_timer
from backend.db.models import Job, ScreeningBatch, ScreeningCandidate, User
from backend.db.session import get_db
from backend.models import (
    BatchFileResult, BatchUploadResult, CandidateComparison, CandidateRankingList, JobAnalytics, JobCreate,
    JobOut, JobParseRequest, JobParseResult, JobStatusUpdate, JobUpdate, ScreeningBatchOut,
    ScreeningCandidateDetail, ScreeningCandidateOut, SkillStat,
)
from backend.routers.resumes import safe_display_name
from backend.services.analysis_service import TIE_BREAK, ranking_key
from backend.storage import get_storage
from matching.ats_scorer import SCORING_VERSION
from preprocessing.jd_parser import parse_job_description

router = APIRouter(tags=["recruiter"])

_UPLOAD_LIMIT = Depends(rate_limit("upload", "rate_limit_upload_per_minute"))
_ANALYSIS_LIMIT = Depends(rate_limit("analysis", "rate_limit_analysis_per_minute"))

# Fields whose change alters scoring (they bump requirements_version)
_SCORING_FIELDS = ("title", "description", "required_skills", "preferred_skills")
RANKING_NOTE = ("Scores are decision-support signals from the documented ATS formula, not hiring decisions. "
                "They use only job-related content of the resume.")


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def get_owned_job(db: Session, user: User, job_id: str) -> Job:
    job = db.scalar(select(Job).where(Job.id == job_id, Job.owner_id == user.id))
    if job is None:
        raise MissingResourceError("Job not found", code="job_not_found")
    return job


def get_owned_candidate(db: Session, user: User, job: Job, candidate_id: str) -> ScreeningCandidate:
    candidate = db.scalar(select(ScreeningCandidate).where(
        ScreeningCandidate.id == candidate_id, ScreeningCandidate.job_id == job.id,
        ScreeningCandidate.owner_id == user.id))
    if candidate is None:
        raise MissingResourceError("Candidate not found", code="candidate_not_found")
    return candidate


def job_text(job: Job) -> str:
    """The text the semantic score compares resumes with."""
    parts = [job.title, job.description or ""]
    if job.required_skills:
        parts.append("Required skills: " + ", ".join(job.required_skills))
    if job.preferred_skills:
        parts.append("Preferred skills: " + ", ".join(job.preferred_skills))
    return "\n".join(p for p in parts if p)


def _candidates(db: Session, job: Job) -> List[ScreeningCandidate]:
    return list(db.scalars(select(ScreeningCandidate).where(ScreeningCandidate.job_id == job.id)
                           .order_by(ScreeningCandidate.created_at, ScreeningCandidate.id)))


def ranked(job: Job, candidates: List[ScreeningCandidate]) -> List[ScreeningCandidateOut]:
    """Parsed candidates in documented ranking order, then failed files (unranked)."""
    parsed = [c for c in candidates if c.parse_status == "parsed" and c.ats_score is not None]
    parsed.sort(key=lambda c: ranking_key(c.ats_score, c.skill_overlap_score, c.semantic_score, f"{c.label}\x00{c.id}"))
    others = [c for c in candidates if c not in parsed]
    return [candidate_out(job, c, rank) for rank, c in enumerate(parsed, start=1)] + \
           [candidate_out(job, c, None) for c in others]


def candidate_out(job: Job, c: ScreeningCandidate, rank: Optional[int]) -> ScreeningCandidateOut:
    result = c.result or {}
    meta = c.extraction_metadata or {}
    return ScreeningCandidateOut(
        id=c.id, rank=rank, label=c.label, batch_id=c.batch_id, parse_status=c.parse_status,
        error_code=c.error_code, error_message=c.error_message, ats_score=c.ats_score,
        semantic_score=c.semantic_score, skill_overlap_score=c.skill_overlap_score, quality_score=c.quality_score,
        matched_skills=result.get("matched_skills", []), missing_skills=result.get("missing_skills", []),
        partial_matches=result.get("partial_matches", []), preferred_matched=result.get("preferred_matched", []),
        preferred_missing=result.get("preferred_missing", []), warnings=meta.get("warnings", []),
        extraction_status=meta.get("extraction_status"), quality_indicator=meta.get("quality_indicator"),
        ocr_used=bool(meta.get("ocr_used")), scoring_version=c.scoring_version,
        stale=c.parse_status == "parsed" and c.scored_requirements_version != job.requirements_version,
        created_at=c.created_at, scored_at=c.scored_at,
    )


def candidate_detail(job: Job, c: ScreeningCandidate, rank: Optional[int]) -> ScreeningCandidateDetail:
    return ScreeningCandidateDetail(**candidate_out(job, c, rank).model_dump(), extracted_text=c.extracted_text,
                                    extraction_metadata=c.extraction_metadata or {}, result=c.result,
                                    file_size=c.file_size)


def job_out(db: Session, job: Job) -> JobOut:
    rows = db.execute(select(ScreeningCandidate.parse_status, ScreeningCandidate.scored_requirements_version)
                      .where(ScreeningCandidate.job_id == job.id)).all()
    parsed = [r for r in rows if r[0] == "parsed"]
    return JobOut(
        id=job.id, title=job.title, organization=job.organization, description=job.description,
        required_skills=job.required_skills, preferred_skills=job.preferred_skills,
        responsibilities=job.responsibilities, min_experience_years=job.min_experience_years,
        max_experience_years=job.max_experience_years, role_level=job.role_level, location=job.location,
        work_mode=job.work_mode, status=job.status, requirements_version=job.requirements_version,
        extraction=job.extraction or {}, created_at=job.created_at, updated_at=job.updated_at,
        closed_at=job.closed_at, candidate_count=len(rows), parsed_count=len(parsed),
        failed_count=len(rows) - len(parsed),
        stale_count=sum(1 for r in parsed if r[1] != job.requirements_version),
    )


def _validate_job(job: Job) -> None:
    if not (job.description or "").strip() and not job.required_skills and not job.preferred_skills:
        raise InvalidInputError("Add a job description or at least one required or preferred skill.",
                                code="job_requirements_missing")
    if (job.min_experience_years is not None and job.max_experience_years is not None
            and job.min_experience_years > job.max_experience_years):
        raise InvalidInputError("Minimum experience cannot be greater than maximum experience.",
                                code="invalid_experience_range")
    overlap = {s.lower() for s in job.required_skills} & {s.lower() for s in job.preferred_skills}
    if overlap:
        raise InvalidInputError("A skill cannot be both required and preferred: " + ", ".join(sorted(overlap)),
                                code="skill_required_and_preferred")


def _score(job: Job, candidate: ScreeningCandidate) -> None:
    """(Re)score a parsed candidate against the job's current requirements."""
    result = analysis_service.score_for_job(candidate.extracted_text, job_text(job),
                                            job.required_skills, job.preferred_skills)
    candidate.ats_score = result["ats_score"]
    candidate.semantic_score = result["semantic_score"]
    candidate.skill_overlap_score = result["skill_overlap_score"]
    candidate.quality_score = result["quality_score"]
    candidate.result = result
    candidate.scoring_version = result["scoring_version"]
    candidate.extractor_version = result["extractor_version"]
    candidate.vocabulary_version = result["vocabulary_version"]
    candidate.scored_requirements_version = job.requirements_version
    candidate.scored_at = datetime.now(timezone.utc)


def _require_not_closed(job: Job) -> None:
    if job.status == "closed":
        raise ConflictError("This job is closed. Reopen it to change it or screen more resumes.", code="job_closed")


# ------------------------------------------------------------------
# Jobs
# ------------------------------------------------------------------

@router.post("/jobs/parse", response_model=APIResponse[JobParseResult], dependencies=[_ANALYSIS_LIMIT])
def parse_job(body: JobParseRequest, user: User = Depends(require_recruiter)):
    """Suggest structured requirements from a job description (nothing is saved)."""
    start_time = start_timer()
    if not body.description.strip():
        raise InvalidInputError("description must not be empty", code="empty_text")
    data = parse_job_description(body.description, body.title,
                                 lambda text: skill_service.extract_skills(text)["extracted_skills"])
    return build_response(success=True, message="Suggested requirements", data=JobParseResult(**data),
                          start_time=start_time)


@router.post("/jobs", response_model=APIResponse[JobOut], status_code=201)
def create_job(body: JobCreate, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    start_time = start_timer()
    fields = body.model_dump(exclude={"extraction", "organization"}, exclude_none=True)
    job = Job(owner_id=user.id, **fields, organization=(body.organization or "").strip() or user.organization,
              extraction=body.extraction or {})
    job.description = (job.description or "").strip()
    for field in ("required_skills", "preferred_skills", "responsibilities"):
        if getattr(job, field) is None:
            setattr(job, field, [])
    for field in ("location", "role_level"):
        setattr(job, field, (getattr(job, field) or "").strip() or None)
    _validate_job(job)
    db.add(job)
    db.flush()
    audit(db, user, "job_created", "job", job.id, status=job.status)
    db.commit()
    return build_response(success=True, message="Job created", data=job_out(db, job), start_time=start_time)


@router.get("/jobs", response_model=APIResponse[List[JobOut]])
def list_jobs(status: Optional[str] = None, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    start_time = start_timer()
    query = select(Job).where(Job.owner_id == user.id)
    if status:
        query = query.where(Job.status == status)
    jobs = db.scalars(query.order_by(Job.updated_at.desc())).all()
    return build_response(success=True, message="Jobs", data=[job_out(db, j) for j in jobs], start_time=start_time)


@router.get("/jobs/{job_id}", response_model=APIResponse[JobOut])
def get_job(job_id: str, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    start_time = start_timer()
    return build_response(success=True, message="Job", data=job_out(db, get_owned_job(db, user, job_id)),
                          start_time=start_time)


@router.patch("/jobs/{job_id}", response_model=APIResponse[JobOut])
def update_job(job_id: str, body: JobUpdate, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    """
    Edit a job. Changing the title, description or skills increases
    `requirements_version`; existing scores are then marked stale until
    POST /jobs/{id}/rescore is run (scores never change silently).
    """
    start_time = start_timer()
    job = get_owned_job(db, user, job_id)
    _require_not_closed(job)
    changes = body.model_dump(exclude_unset=True)
    scoring_changed = False
    for field, value in changes.items():
        if field in ("description", "organization", "location", "role_level") and isinstance(value, str):
            value = value.strip() or (None if field != "description" else "")
        if field in ("required_skills", "preferred_skills", "responsibilities") and value is None:
            value = []
        if getattr(job, field) != value:
            scoring_changed = scoring_changed or field in _SCORING_FIELDS
            setattr(job, field, value)
    _validate_job(job)
    if scoring_changed:
        job.requirements_version += 1
    audit(db, user, "job_updated", "job", job.id, fields=sorted(changes), requirements_changed=scoring_changed)
    db.commit()
    return build_response(success=True, message="Job updated", data=job_out(db, job), start_time=start_time)


@router.post("/jobs/{job_id}/status", response_model=APIResponse[JobOut])
def set_job_status(job_id: str, body: JobStatusUpdate, user: User = Depends(require_recruiter),
                   db: Session = Depends(get_db)):
    """Publish (open), pause, close or reopen a job. Every change is kept in the audit log."""
    start_time = start_timer()
    job = get_owned_job(db, user, job_id)
    previous = job.status
    if previous != body.status:
        job.status = body.status
        job.closed_at = datetime.now(timezone.utc) if body.status == "closed" else None
        audit(db, user, "job_status_changed", "job", job.id, previous=previous, status=body.status)
        db.commit()
    return build_response(success=True, message=f"Job {body.status}", data=job_out(db, job), start_time=start_time)


@router.delete("/jobs/{job_id}", response_model=APIResponse[None])
def delete_job(job_id: str, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    """Permanently delete a job with its screening batches, candidates and stored resume copies."""
    start_time = start_timer()
    job = get_owned_job(db, user, job_id)
    keys = [k for k in db.scalars(select(ScreeningCandidate.storage_key).where(ScreeningCandidate.job_id == job.id)) if k]
    db.delete(job)
    audit(db, user, "job_deleted", "job", job_id, files=len(keys))
    db.commit()
    storage = get_storage()
    for key in keys:
        storage.delete(key)
    return build_response(success=True, message="Job deleted", start_time=start_time)


# ------------------------------------------------------------------
# Batch screening
# ------------------------------------------------------------------

def _process_file(db: Session, user: User, job: Job, batch: ScreeningBatch, filename: str, content: bytes,
                  enable_ocr: bool, existing: Optional[ScreeningCandidate] = None) -> BatchFileResult:
    """
    Parse, store and score one file in its own transaction, so one failed
    file never affects the others. A failure is stored as a 'failed' row
    (no file kept) so it is visible and can be retried.
    """
    label = safe_display_name(filename)
    storage = get_storage()
    key = None
    try:
        parsed = resume_service.process_uploaded_resume(content, enable_ocr=enable_ocr)
        duplicate = db.scalar(select(ScreeningCandidate).where(
            ScreeningCandidate.job_id == job.id, ScreeningCandidate.content_hash == parsed["content_hash"]))
        if duplicate is not None and duplicate is not existing:
            return BatchFileResult(label=label, status="duplicate", candidate_id=duplicate.id,
                                   message=f"Same file already screened for this job as '{duplicate.label}'.")
        key = storage.save(content)
        candidate = existing or ScreeningCandidate(job_id=job.id, owner_id=user.id, batch_id=batch.id)
        old_key = candidate.storage_key
        candidate.label, candidate.batch_id = label, batch.id
        candidate.storage_key, candidate.content_hash, candidate.file_size = key, parsed["content_hash"], len(content)
        candidate.parse_status, candidate.error_code, candidate.error_message = "parsed", None, None
        candidate.extracted_text = parsed["text"]
        candidate.extraction_metadata = parsed["extraction_metadata"]
        _score(job, candidate)
        db.add(candidate)
        db.commit()
        if old_key:
            storage.delete(old_key)
        return BatchFileResult(label=label, status="parsed", candidate_id=candidate.id,
                               warnings=parsed["extraction_metadata"].get("warnings", []))
    except TalentSyncError as exc:
        error_code, message = exc.code or "processing_failed", exc.message
    except Exception:  # never let one file break the batch; details stay in the server log only
        logger.exception("screening_file_failed job=%s", job.id)
        error_code, message = "processing_failed", "This file could not be processed. Try again or use another file."
    db.rollback()
    if key:
        storage.delete(key)
    candidate = existing if existing is not None else ScreeningCandidate(
        job_id=job.id, owner_id=user.id, batch_id=batch.id)
    if existing is not None:
        db.add(existing)
    candidate.label, candidate.batch_id = label, batch.id
    candidate.parse_status, candidate.error_code, candidate.error_message = "failed", error_code, message[:500]
    candidate.file_size = len(content)
    if existing is None:
        db.add(candidate)
    db.commit()
    return BatchFileResult(label=label, status="failed", candidate_id=candidate.id, error_code=error_code,
                           message=message)


def _finish_batch(db: Session, batch: ScreeningBatch, results: List[BatchFileResult]) -> ScreeningBatchOut:
    batch = db.get(ScreeningBatch, batch.id)
    batch.file_count = len(results)
    batch.parsed_count = sum(r.status == "parsed" for r in results)
    batch.failed_count = sum(r.status == "failed" for r in results)
    batch.duplicate_count = sum(r.status == "duplicate" for r in results)
    batch.status = ("completed" if batch.failed_count == 0 else
                    "failed" if batch.parsed_count == 0 and batch.duplicate_count == 0 else "completed_with_errors")
    db.commit()
    return batch_out(batch, None)


def batch_out(batch: ScreeningBatch, job_title: Optional[str]) -> ScreeningBatchOut:
    return ScreeningBatchOut(id=batch.id, job_id=batch.job_id, job_title=job_title, status=batch.status,
                             file_count=batch.file_count, parsed_count=batch.parsed_count,
                             failed_count=batch.failed_count, duplicate_count=batch.duplicate_count,
                             created_at=batch.created_at)


@router.post("/jobs/{job_id}/candidates", response_model=APIResponse[BatchUploadResult], status_code=201,
             dependencies=[_UPLOAD_LIMIT])
async def upload_candidates(job_id: str, files: List[UploadFile] = File(...), enable_ocr: bool = True,
                            user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    """
    Upload up to MAX_BATCH_FILES resume PDFs for one job. Each file is
    validated, parsed, stored privately and scored independently; the
    response lists every file as parsed, failed (with error_code) or
    duplicate (same file already screened for this job; not stored again).
    """
    start_time = start_timer()
    job = get_owned_job(db, user, job_id)
    _require_not_closed(job)
    if len(files) > settings.max_batch_files:
        raise InvalidInputError(f"Upload at most {settings.max_batch_files} files at a time.", code="batch_too_large")
    existing = db.scalar(select(func.count()).select_from(ScreeningCandidate).where(ScreeningCandidate.job_id == job.id))
    if existing + len(files) > settings.max_job_candidates:
        raise InvalidInputError(f"A job can hold at most {settings.max_job_candidates} candidates "
                                f"({existing} already). Remove candidates or create another job.",
                                code="job_candidate_limit")
    batch = ScreeningBatch(owner_id=user.id, job_id=job.id, status="processing", file_count=len(files))
    db.add(batch)
    db.commit()

    results = []
    for upload in files:
        try:
            content = await read_upload(upload)
        except TalentSyncError as exc:
            content = b""
            candidate = ScreeningCandidate(job_id=job.id, owner_id=user.id, batch_id=batch.id,
                                           label=safe_display_name(upload.filename), parse_status="failed",
                                           error_code=exc.code, error_message=exc.message[:500])
            db.add(candidate)
            db.commit()
            results.append(BatchFileResult(label=candidate.label, status="failed", candidate_id=candidate.id,
                                           error_code=exc.code, message=exc.message))
            continue
        results.append(_process_file(db, user, job, batch, upload.filename, content, enable_ocr))

    data = BatchUploadResult(batch=_finish_batch(db, batch, results), files=results)
    audit(db, user, "screening_batch_uploaded", "job", job.id, batch=batch.id, files=len(results),
          parsed=data.batch.parsed_count, failed=data.batch.failed_count, duplicates=data.batch.duplicate_count)
    db.commit()
    logger.info("screening_batch job=%s files=%s parsed=%s failed=%s duplicates=%s", job.id, len(results),
                data.batch.parsed_count, data.batch.failed_count, data.batch.duplicate_count)
    return build_response(success=True, message="Batch processed", data=data, start_time=start_time)


@router.post("/jobs/{job_id}/candidates/{candidate_id}/retry", response_model=APIResponse[BatchFileResult],
             dependencies=[_UPLOAD_LIMIT])
async def retry_candidate(job_id: str, candidate_id: str, file: UploadFile = File(...), enable_ocr: bool = True,
                          user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    """Replace a failed file with a new upload (for example a text-based PDF instead of a scan)."""
    start_time = start_timer()
    job = get_owned_job(db, user, job_id)
    _require_not_closed(job)
    candidate = get_owned_candidate(db, user, job, candidate_id)
    if candidate.parse_status != "failed":
        raise ConflictError("Only failed files can be retried. Use re-score for parsed candidates.",
                            code="candidate_not_failed")
    content = await read_upload(file)
    batch = db.get(ScreeningBatch, candidate.batch_id)
    result = _process_file(db, user, job, batch, file.filename, content, enable_ocr, existing=candidate)
    audit(db, user, "screening_candidate_retried", "screening_candidate", candidate.id, status=result.status)
    db.commit()
    return build_response(success=True, message=f"Retry {result.status}", data=result, start_time=start_time)


@router.post("/jobs/{job_id}/rescore", response_model=APIResponse[CandidateRankingList], dependencies=[_ANALYSIS_LIMIT])
def rescore(job_id: str, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    """Re-score every parsed candidate against the job's current requirements (from the stored text)."""
    start_time = start_timer()
    job = get_owned_job(db, user, job_id)
    count = 0
    for candidate in _candidates(db, job):
        if candidate.parse_status == "parsed":
            _score(job, candidate)
            count += 1
    audit(db, user, "screening_rescored", "job", job.id, candidates=count)
    db.commit()
    return build_response(success=True, message=f"{count} candidates re-scored",
                          data=ranking_list(job, _candidates(db, job)), start_time=start_time)


def ranking_list(job: Job, candidates: List[ScreeningCandidate]) -> CandidateRankingList:
    return CandidateRankingList(job_id=job.id, requirements_version=job.requirements_version,
                                scoring_version=SCORING_VERSION, tie_break=TIE_BREAK.replace("candidate_id", "label, id"),
                                candidates=ranked(job, candidates), note=RANKING_NOTE)


@router.get("/jobs/{job_id}/candidates", response_model=APIResponse[CandidateRankingList])
def list_candidates(job_id: str, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    """All candidates of the job: parsed ones ranked, then failed files. Filtering/sorting never changes rank."""
    start_time = start_timer()
    job = get_owned_job(db, user, job_id)
    return build_response(success=True, message="Candidates", data=ranking_list(job, _candidates(db, job)),
                          start_time=start_time)


@router.get("/jobs/{job_id}/candidates/{candidate_id}", response_model=APIResponse[ScreeningCandidateDetail])
def get_candidate(job_id: str, candidate_id: str, user: User = Depends(require_recruiter),
                  db: Session = Depends(get_db)):
    """Full screening detail, including the extracted text so parsing can be checked."""
    start_time = start_timer()
    job = get_owned_job(db, user, job_id)
    candidate = get_owned_candidate(db, user, job, candidate_id)
    rank = next((c.rank for c in ranked(job, _candidates(db, job)) if c.id == candidate.id), None)
    return build_response(success=True, message="Candidate", data=candidate_detail(job, candidate, rank),
                          start_time=start_time)


@router.delete("/jobs/{job_id}/candidates/{candidate_id}", response_model=APIResponse[None])
def remove_candidate(job_id: str, candidate_id: str, user: User = Depends(require_recruiter),
                     db: Session = Depends(get_db)):
    """Remove a candidate from the job: its stored resume copy, text and scores are deleted."""
    start_time = start_timer()
    job = get_owned_job(db, user, job_id)
    candidate = get_owned_candidate(db, user, job, candidate_id)
    key = candidate.storage_key
    db.delete(candidate)
    audit(db, user, "screening_candidate_removed", "job", job.id)
    db.commit()
    if key:
        get_storage().delete(key)
    return build_response(success=True, message="Candidate removed", start_time=start_time)


# ------------------------------------------------------------------
# Comparison, analytics, export, history
# ------------------------------------------------------------------

def _coverage(skills: List[str], candidates: List[ScreeningCandidateOut], preferred: bool) -> Dict[str, Dict[str, str]]:
    table = {}
    for skill in skills:
        row = {}
        for c in candidates:
            matched = c.preferred_matched if preferred else c.matched_skills
            partial = set() if preferred else {p.skill for p in c.partial_matches}
            row[c.id] = "matched" if skill in matched else "partial" if skill in partial else "missing"
        table[skill] = row
    return table


@router.get("/jobs/{job_id}/compare", response_model=APIResponse[CandidateComparison])
def compare_candidates(job_id: str, ids: str, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    """Compare 2-4 parsed candidates of one job on the same criteria (`ids` comma-separated)."""
    start_time = start_timer()
    job = get_owned_job(db, user, job_id)
    wanted = [i for i in dict.fromkeys(x.strip() for x in ids.split(",")) if i]
    if not 2 <= len(wanted) <= settings.max_compare_candidates:
        raise InvalidInputError(f"Choose between 2 and {settings.max_compare_candidates} candidates.",
                                code="invalid_comparison_size")
    by_id = {c.id: c for c in ranked(job, _candidates(db, job))}
    missing = [i for i in wanted if i not in by_id]
    if missing:
        raise MissingResourceError("Candidate not found", code="candidate_not_found")
    chosen = [by_id[i] for i in wanted]
    if any(c.parse_status != "parsed" for c in chosen):
        raise InvalidInputError("Only parsed candidates can be compared.", code="candidate_not_parsed")
    warnings = []
    if len({c.scoring_version for c in chosen}) > 1:
        warnings.append("These candidates were scored with different scoring versions; re-score the job before comparing.")
    if any(c.stale for c in chosen):
        warnings.append("Some scores were calculated before the job requirements changed; re-score the job.")
    skills = job.required_skills or sorted({s for c in chosen for s in c.matched_skills + c.missing_skills})
    data = CandidateComparison(
        job_id=job.id, candidates=chosen, required_skills=skills, preferred_skills=job.preferred_skills,
        required_coverage=_coverage(skills, chosen, preferred=False),
        preferred_coverage=_coverage(job.preferred_skills, chosen, preferred=True), warnings=warnings,
    )
    return build_response(success=True, message="Comparison", data=data, start_time=start_time)


def _stats(counter: Counter, total: int, limit: int = 10) -> List[SkillStat]:
    return [SkillStat(skill=s, count=n, share=round(n / total, 3) if total else 0.0)
            for s, n in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]]


@router.get("/jobs/{job_id}/analytics", response_model=APIResponse[JobAnalytics])
def job_analytics(job_id: str, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    """Aggregates for this job only (no names). Unavailable values are null, not zero."""
    start_time = start_timer()
    job = get_owned_job(db, user, job_id)
    rows = ranked(job, _candidates(db, job))
    parsed = [r for r in rows if r.parse_status == "parsed" and r.ats_score is not None]
    scores = [r.ats_score for r in parsed]
    buckets = [{"range": f"{low}-{low + 19 if low < 80 else 100}",
                "count": sum(1 for s in scores if low <= s < low + 20 or (low == 80 and s == 100))}
               for low in range(0, 100, 20)]
    required = job.required_skills or sorted({s for r in parsed for s in r.matched_skills + r.missing_skills})
    coverage = Counter({skill: sum(skill in r.matched_skills for r in parsed) for skill in required})
    n = len(parsed)
    note = (f"Based on {n} parsed resume(s) uploaded to this job. "
            + ("A small sample: do not read it as a hiring-market trend." if n < 30 else
               "Describes this batch only, not the wider market."))
    data = JobAnalytics(
        job_id=job.id, candidates_total=len(rows), parsed=n, failed=sum(r.parse_status == "failed" for r in rows),
        stale=sum(r.stale for r in rows), sample_size_note=note, score_distribution=buckets,
        average_ats_score=round(statistics.mean(scores), 2) if scores else None,
        median_ats_score=round(statistics.median(scores), 2) if scores else None,
        required_skill_coverage=_stats(coverage, n, limit=60),
        common_matched_skills=_stats(Counter(s for r in parsed for s in r.matched_skills), n),
        common_missing_skills=_stats(Counter(s for r in parsed for s in r.missing_skills), n),
        failure_reasons=dict(Counter(r.error_code or "unknown" for r in rows if r.parse_status == "failed")),
    )
    return build_response(success=True, message="Analytics", data=data, start_time=start_time)


_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def csv_safe(value) -> str:
    """Neutralise spreadsheet formula injection (a leading =, +, -, @, tab or CR)."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(_FORMULA_PREFIXES) else text


EXPORT_COLUMNS = [
    ("rank", "Position among parsed candidates (blank for failed files)"),
    ("candidate", "File name as uploaded"),
    ("parse_status", "parsed or failed"),
    ("ats_score", "Overall score 0-100 (documented ATS formula)"),
    ("semantic_score", "Similarity of resume and job text 0-100"),
    ("skill_overlap_score", "Share of required skills found 0-100"),
    ("quality_score", "Resume structure/quality signal 0-100"),
    ("matched_required", "Required skills found"),
    ("missing_required", "Required skills not found"),
    ("partial_required", "Missing skills with a related skill in the resume"),
    ("preferred_matched", "Preferred skills found"),
    ("warnings", "Extraction warnings"),
    ("error", "Why the file failed"),
    ("stale", "yes = scored before the last requirements change"),
]


@router.get("/jobs/{job_id}/export.csv")
def export_csv(job_id: str, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    """CSV of the job's screening results (no resume text). The export is recorded in the audit log."""
    job = get_owned_job(db, user, job_id)
    rows = ranked(job, _candidates(db, job))
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([csv_safe(f"TalentSync screening export: {job.title}")])
    writer.writerow([csv_safe(f"Exported {datetime.now(timezone.utc).isoformat()} by {user.email}; job status "
                              f"{job.status}; requirements version {job.requirements_version}; scoring {SCORING_VERSION}")])
    writer.writerow([csv_safe(RANKING_NOTE)])
    writer.writerow([])
    writer.writerow([name for name, _ in EXPORT_COLUMNS])
    for r in rows:
        writer.writerow([csv_safe(v) for v in (
            r.rank or "", r.label, r.parse_status,
            *("" if s is None else round(s, 2) for s in (r.ats_score, r.semantic_score, r.skill_overlap_score, r.quality_score)),
            "; ".join(r.matched_skills), "; ".join(r.missing_skills), "; ".join(p.skill for p in r.partial_matches),
            "; ".join(r.preferred_matched), "; ".join(r.warnings), r.error_message or "", "yes" if r.stale else "",
        )])
    writer.writerow([])
    writer.writerow(["Column definitions"])
    for name, meaning in EXPORT_COLUMNS:
        writer.writerow([name, meaning])
    audit(db, user, "screening_exported", "job", job.id, rows=len(rows))
    db.commit()
    return Response(buffer.getvalue().encode("utf-8-sig"), media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="screening-{job.id[:8]}.csv"',
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    })


@router.get("/screenings", response_model=APIResponse[List[ScreeningBatchOut]])
def list_batches(user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    """The recruiter's screening batches across all their jobs, newest first."""
    start_time = start_timer()
    rows = db.execute(select(ScreeningBatch, Job.title).join(Job, Job.id == ScreeningBatch.job_id)
                      .where(ScreeningBatch.owner_id == user.id, Job.owner_id == user.id)
                      .order_by(ScreeningBatch.created_at.desc())).all()
    return build_response(success=True, message="Screening history",
                          data=[batch_out(b, title) for b, title in rows], start_time=start_time)
