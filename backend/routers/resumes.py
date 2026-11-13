"""Candidate resume library: upload, versions, retrieval, download and deletion."""

import re
from typing import List

from fastapi import APIRouter, Depends, File, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from backend.auth import audit, rate_limit, require_candidate
from backend.core.exceptions import MissingResourceError
from backend.core.logger import logger
from backend.core.responses import APIResponse, build_response, start_timer
from backend.db.models import Resume, ResumeVersion, User
from backend.db.session import get_db
from backend.models import ResumeOut, ResumeRename, ResumeVersionDetail, ResumeVersionOut
from backend.container import read_upload, resume_service
from backend.storage import get_storage

router = APIRouter(prefix="/resumes", tags=["resumes"])

_UPLOAD_LIMIT = Depends(rate_limit("upload", "rate_limit_upload_per_minute"))


def safe_display_name(filename: str) -> str:
    """Client filename for display only: no path, no control characters."""
    name = re.split(r"[\\/]", filename or "")[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    return (name or "resume.pdf")[:255]


def version_out(version: ResumeVersion) -> ResumeVersionOut:
    return ResumeVersionOut(
        version_number=version.version_number, original_filename=version.original_filename,
        file_size=version.file_size, content_hash=version.content_hash, parse_status=version.parse_status,
        parser_version=version.parser_version, extraction_metadata=version.extraction_metadata,
        created_at=version.created_at,
    )


def resume_out(resume: Resume, include_versions: bool = False) -> ResumeOut:
    versions = sorted(resume.versions, key=lambda v: v.version_number)
    return ResumeOut(
        id=resume.id, display_name=resume.display_name, created_at=resume.created_at,
        updated_at=resume.updated_at, latest_version=version_out(versions[-1]),
        version_count=len(versions), versions=[version_out(v) for v in versions] if include_versions else [],
    )


def get_owned_resume(db: Session, user: User, resume_id: str) -> Resume:
    """The user's own resume, or 404 (also for other users' ids)."""
    resume = db.scalar(select(Resume).options(selectinload(Resume.versions))
                       .where(Resume.id == resume_id, Resume.owner_id == user.id))
    if resume is None:
        raise MissingResourceError("Resume not found", code="resume_not_found")
    return resume


def _store_version(db: Session, resume: Resume, number: int, file: UploadFile, content: bytes,
                   enable_ocr: bool) -> ResumeVersion:
    """Parse first; store the file only if parsing succeeded; remove it if the DB write fails."""
    parsed = resume_service.process_uploaded_resume(content, enable_ocr=enable_ocr)
    storage = get_storage()
    key = storage.save(content)
    try:
        version = ResumeVersion(
            resume_id=resume.id, version_number=number, storage_key=key,
            original_filename=safe_display_name(file.filename), file_size=len(content),
            content_hash=parsed["content_hash"], parse_status=parsed["extraction_metadata"]["extraction_status"],
            parser_version=parsed["extraction_metadata"]["parser_version"], extracted_text=parsed["text"],
            extraction_metadata=parsed["extraction_metadata"],
        )
        db.add(version)
        db.flush()
    except Exception:
        storage.delete(key)
        raise
    return version


@router.post("", response_model=APIResponse[ResumeOut], status_code=201, dependencies=[_UPLOAD_LIMIT])
async def upload_resume(file: UploadFile = File(...), enable_ocr: bool = True,
                        user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    """
    Upload a new resume (version 1). Nothing is stored when the PDF is
    invalid or no text can be extracted (same error codes as /upload_resume).
    """
    start_time = start_timer()
    content = await read_upload(file)
    resume = Resume(owner_id=user.id, display_name=safe_display_name(file.filename))
    db.add(resume)
    db.flush()
    storage_key = None
    try:
        version = _store_version(db, resume, 1, file, content, enable_ocr)
        storage_key = version.storage_key
        audit(db, user, "resume_uploaded", "resume", resume.id, version=1)
        db.commit()
    except Exception:
        db.rollback()
        if storage_key:
            get_storage().delete(storage_key)
        raise
    db.refresh(resume)
    logger.info("resume_stored version=1")
    return build_response(success=True, message="Resume uploaded", data=resume_out(resume), start_time=start_time)


@router.post("/{resume_id}/versions", response_model=APIResponse[ResumeOut], status_code=201,
             dependencies=[_UPLOAD_LIMIT])
async def upload_version(resume_id: str, file: UploadFile = File(...), enable_ocr: bool = True,
                         user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    """Add a new version to an existing resume. Earlier versions and their analyses are unchanged."""
    start_time = start_timer()
    resume = get_owned_resume(db, user, resume_id)
    content = await read_upload(file)
    number = (db.scalar(select(func.max(ResumeVersion.version_number))
                        .where(ResumeVersion.resume_id == resume.id)) or 0) + 1
    storage_key = None
    try:
        version = _store_version(db, resume, number, file, content, enable_ocr)
        storage_key = version.storage_key
        audit(db, user, "resume_version_uploaded", "resume", resume.id, version=number)
        db.commit()
    except Exception:
        db.rollback()
        if storage_key:
            get_storage().delete(storage_key)
        raise
    db.expire_all()
    resume = get_owned_resume(db, user, resume_id)
    return build_response(success=True, message=f"Version {number} uploaded",
                          data=resume_out(resume, include_versions=True), start_time=start_time)


@router.get("", response_model=APIResponse[List[ResumeOut]])
def list_resumes(user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    start_time = start_timer()
    resumes = db.scalars(select(Resume).options(selectinload(Resume.versions))
                         .where(Resume.owner_id == user.id).order_by(Resume.updated_at.desc())).all()
    return build_response(success=True, message="Resumes", data=[resume_out(r) for r in resumes],
                          start_time=start_time)


@router.get("/{resume_id}", response_model=APIResponse[ResumeOut])
def get_resume(resume_id: str, user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    start_time = start_timer()
    resume = get_owned_resume(db, user, resume_id)
    return build_response(success=True, message="Resume", data=resume_out(resume, include_versions=True),
                          start_time=start_time)


@router.patch("/{resume_id}", response_model=APIResponse[ResumeOut])
def rename_resume(resume_id: str, body: ResumeRename, user: User = Depends(require_candidate),
                  db: Session = Depends(get_db)):
    """Change the display name (versions, files and analyses are unchanged)."""
    start_time = start_timer()
    resume = get_owned_resume(db, user, resume_id)
    name = safe_display_name(body.display_name)
    resume.display_name = name
    audit(db, user, "resume_renamed", "resume", resume.id)
    db.commit()
    resume = get_owned_resume(db, user, resume_id)
    return build_response(success=True, message="Resume renamed", data=resume_out(resume, include_versions=True),
                          start_time=start_time)


def _owned_version(db: Session, user: User, resume_id: str, number: int) -> ResumeVersion:
    resume = get_owned_resume(db, user, resume_id)
    for version in resume.versions:
        if version.version_number == number:
            return version
    raise MissingResourceError("Resume version not found", code="resume_version_not_found")


@router.get("/{resume_id}/versions/{number}", response_model=APIResponse[ResumeVersionDetail])
def get_version(resume_id: str, number: int, user: User = Depends(require_candidate),
                db: Session = Depends(get_db)):
    """Version metadata plus the extracted text (so the candidate can review what was read)."""
    start_time = start_timer()
    version = _owned_version(db, user, resume_id, number)
    data = ResumeVersionDetail(**version_out(version).model_dump(), extracted_text=version.extracted_text)
    return build_response(success=True, message="Resume version", data=data, start_time=start_time)


@router.get("/{resume_id}/versions/{number}/file")
def download_version(resume_id: str, number: int, user: User = Depends(require_candidate),
                     db: Session = Depends(get_db)):
    """The original PDF, only to its owner, as a download (never rendered inline)."""
    version = _owned_version(db, user, resume_id, number)
    try:
        content = get_storage().read(version.storage_key)
    except FileNotFoundError:
        raise MissingResourceError("The stored file is missing", code="file_missing")
    return Response(content, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="resume-v{number}.pdf"',
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
    })


@router.delete("/{resume_id}", response_model=APIResponse[None])
def delete_resume(resume_id: str, user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    """
    Permanently delete a resume: all versions, stored files, extracted text
    and every analysis made from it.
    """
    start_time = start_timer()
    resume = get_owned_resume(db, user, resume_id)
    keys = [v.storage_key for v in resume.versions]
    db.delete(resume)
    audit(db, user, "resume_deleted", "resume", resume_id, versions=len(keys))
    db.commit()
    storage = get_storage()
    for key in keys:
        storage.delete(key)
    return build_response(success=True, message="Resume deleted", start_time=start_time)
