"""
ORM models. See docs/DATABASE.md for the schema description, ownership
rules and deletion behaviour. Every change here needs an Alembic migration.
"""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.session import Base


def new_id() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


ROLES = ("candidate", "recruiter")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('candidate', 'recruiter')", name="ck_users_role"),
        CheckConstraint("status IN ('active', 'deactivated')", name="ck_users_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True)  # stored normalised (lower-case)
    # Null only for accounts created with a verified external identity.
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    organization: Mapped[Optional[str]] = mapped_column(String(200))  # recruiters (optional)
    target_role: Mapped[Optional[str]] = mapped_column(String(255))  # candidates (optional, user-supplied)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    google_identity: Mapped[Optional["GoogleIdentity"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False,
    )


class UserSession(Base):
    """Server-side session. Only a SHA-256 hash of the cookie token is stored."""
    __tablename__ = "user_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    auth_method: Mapped[str] = mapped_column(String(20), nullable=False, default="password")


class GoogleIdentity(Base):
    """Google OIDC identity linked explicitly to one TalentSync account."""
    __tablename__ = "google_identities"
    __table_args__ = (
        UniqueConstraint("subject", name="uq_google_identities_subject"),
        UniqueConstraint("user_id", name="uq_google_identities_user"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    linked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    user: Mapped[User] = relationship(back_populates="google_identity")


class GoogleOAuthPending(Base):
    """Short-lived, one-time onboarding state; tokens are stored hashed."""
    __tablename__ = "google_oauth_pending"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    subject: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Resume(Base):
    """A candidate's resume (the document); its files and text live in versions."""
    __tablename__ = "resumes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    versions: Mapped[List["ResumeVersion"]] = relationship(
        back_populates="resume", cascade="all, delete-orphan", passive_deletes=True,
        order_by="ResumeVersion.version_number",
    )


class ResumeVersion(Base):
    """One uploaded file of a resume. Immutable once created."""
    __tablename__ = "resume_versions"
    __table_args__ = (UniqueConstraint("resume_id", "version_number", name="uq_resume_version_number"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    resume_id: Mapped[str] = mapped_column(ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_key: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)  # display only
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False, default="application/pdf")
    parse_status: Mapped[str] = mapped_column(String(20), nullable=False)  # ok | partial
    parser_version: Mapped[str] = mapped_column(String(40), nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False)
    extraction_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    resume: Mapped[Resume] = relationship(back_populates="versions")


class Analysis(Base):
    """
    Immutable result of analysing one resume version (optionally against a
    supplied job description). Stores the versions that produced it.
    """
    __tablename__ = "analyses"
    __table_args__ = (Index("ix_analyses_owner_created", "owner_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    resume_version_id: Mapped[str] = mapped_column(
        ForeignKey("resume_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    job_title: Mapped[Optional[str]] = mapped_column(String(255))
    job_description: Mapped[Optional[str]] = mapped_column(Text)  # only when supplied by the user
    job_source: Mapped[str] = mapped_column(String(20), nullable=False)
    ats_score: Mapped[Optional[float]] = mapped_column(Float)
    semantic_score: Mapped[Optional[float]] = mapped_column(Float)
    skill_overlap_score: Mapped[Optional[float]] = mapped_column(Float)
    quality_score: Mapped[Optional[float]] = mapped_column(Float)
    scoring_version: Mapped[str] = mapped_column(String(40), nullable=False)
    extractor_version: Mapped[str] = mapped_column(String(40), nullable=False)
    vocabulary_version: Mapped[str] = mapped_column(String(40), nullable=False)
    retrieval_method: Mapped[Optional[str]] = mapped_column(String(20))
    semantic_method: Mapped[Optional[str]] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="completed")
    result: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    resume_version: Mapped[ResumeVersion] = relationship()
    skills: Mapped[List["ExtractedSkill"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan", passive_deletes=True)


class ExtractedSkill(Base):
    __tablename__ = "extracted_skills"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False, index=True)
    skill: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    method: Mapped[str] = mapped_column(String(30), nullable=False)
    section: Mapped[Optional[str]] = mapped_column(String(40))
    evidence: Mapped[Optional[str]] = mapped_column(Text)
    evidence_type: Mapped[str] = mapped_column(String(30), nullable=False)

    analysis: Mapped[Analysis] = relationship(back_populates="skills")


CONSENT_PURPOSES = ("gemini_resume_feedback", "gemini_career_roadmap")


class ConsentRecord(Base):
    """Append-only consent log. The latest record per (user, purpose) is the current decision."""
    __tablename__ = "consent_records"
    __table_args__ = (
        CheckConstraint("decision IN ('granted', 'withdrawn')", name="ck_consent_decision"),
        Index("ix_consent_user_purpose_created", "user_id", "purpose", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    purpose: Mapped[str] = mapped_column(String(60), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False, default="google_gemini")
    decision: Mapped[str] = mapped_column(String(20), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class AuditEvent(Base):
    """Security-relevant actions. Never stores resume text, passwords or tokens."""
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    actor_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    resource_type: Mapped[Optional[str]] = mapped_column(String(40))
    resource_id: Mapped[Optional[str]] = mapped_column(String(36))
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class SavedAiArtifact(Base):
    """A validated Gemini result and its user-owned checklist progress.

    Roadmaps and feedback are immutable generations; checklist state is the
    only mutable part. JSON is appropriate here because the validated output
    schema is versioned application data, while every item receives a stable
    UUID before it is saved.
    """
    __tablename__ = "saved_ai_artifacts"
    __table_args__ = (
        CheckConstraint("kind IN ('roadmap', 'resume_feedback')", name="ck_saved_ai_artifact_kind"),
        Index("ix_saved_ai_owner_kind_created", "owner_id", "kind", "created_at"),
        Index("ix_saved_ai_analysis_kind_created", "analysis_id", "kind", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    progress: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    schema_version: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


# ------------------------------------------------------------------
# Recruiter jobs and screening (Phase 5)
# ------------------------------------------------------------------

JOB_STATUSES = ("draft", "open", "paused", "closed")
WORK_MODES = ("onsite", "hybrid", "remote")


class Job(Base):
    """
    A recruiter's job. Required and preferred skills are kept separate and
    are confirmed by the recruiter; `extraction` keeps what the parser
    suggested. `requirements_version` increases whenever anything that
    affects scoring changes, so stale screening scores can be detected.
    """
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'open', 'paused', 'closed')", name="ck_jobs_status"),
        CheckConstraint("work_mode IS NULL OR work_mode IN ('onsite', 'hybrid', 'remote')", name="ck_jobs_work_mode"),
        Index("ix_jobs_owner_created", "owner_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    organization: Mapped[Optional[str]] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    required_skills: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    preferred_skills: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    responsibilities: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    min_experience_years: Mapped[Optional[int]] = mapped_column(Integer)
    max_experience_years: Mapped[Optional[int]] = mapped_column(Integer)
    role_level: Mapped[Optional[str]] = mapped_column(String(40))
    location: Mapped[Optional[str]] = mapped_column(String(200))
    work_mode: Mapped[Optional[str]] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    requirements_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    extraction: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class ScreeningBatch(Base):
    """One upload of candidate resumes for a job."""
    __tablename__ = "screening_batches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)  # completed | completed_with_errors | failed
    file_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    parsed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class ScreeningCandidate(Base):
    """
    One resume uploaded by a recruiter for one job: the recruiter's own copy,
    never linked to a candidate account. Failed files are kept as rows (with
    the error and no file) so they are not silently omitted and can be retried.
    """
    __tablename__ = "screening_candidates"
    __table_args__ = (
        CheckConstraint("parse_status IN ('parsed', 'failed')", name="ck_screening_parse_status"),
        UniqueConstraint("job_id", "content_hash", name="uq_screening_job_content"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_id: Mapped[str] = mapped_column(ForeignKey("screening_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(255), nullable=False)  # client filename, display only
    storage_key: Mapped[Optional[str]] = mapped_column(String(80), unique=True)
    content_hash: Mapped[Optional[str]] = mapped_column(String(64))  # parsed files only
    file_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    parse_status: Mapped[str] = mapped_column(String(20), nullable=False)
    error_code: Mapped[Optional[str]] = mapped_column(String(60))
    error_message: Mapped[Optional[str]] = mapped_column(String(500))
    extracted_text: Mapped[Optional[str]] = mapped_column(Text)
    extraction_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    ats_score: Mapped[Optional[float]] = mapped_column(Float)
    semantic_score: Mapped[Optional[float]] = mapped_column(Float)
    skill_overlap_score: Mapped[Optional[float]] = mapped_column(Float)
    quality_score: Mapped[Optional[float]] = mapped_column(Float)
    result: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    scored_requirements_version: Mapped[Optional[int]] = mapped_column(Integer)
    scoring_version: Mapped[Optional[str]] = mapped_column(String(40))
    extractor_version: Mapped[Optional[str]] = mapped_column(String(40))
    vocabulary_version: Mapped[Optional[str]] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    scored_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
