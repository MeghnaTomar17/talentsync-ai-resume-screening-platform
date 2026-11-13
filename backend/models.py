"""
Pydantic Models for TalentSync API

Request and response models for all API endpoints.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


# ============================================================
# RESUME UPLOAD & PARSING MODELS
# ============================================================

class ResumeUploadData(BaseModel):
    """Parsed resume payload."""
    resume_id: Optional[str] = None
    resume_text: Optional[str] = None
    cleaned_text: Optional[str] = None
    extraction_metadata: Optional[Dict[str, Any]] = None


ResumeUploadResponse = ResumeUploadData


# ============================================================
# RESUME ANALYSIS MODELS
# ============================================================

class AnalyzeResumeRequest(BaseModel):
    """Request to analyze a resume."""
    resume_text: str = Field(..., description="Extracted text from resume")
    enable_llm: bool = Field(
        default=False,
        description="Reserved. Gemini skill extraction needs explicit user consent and is rejected by the API"
    )
    job_description: Optional[str] = Field(
        default=None,
        description="Target job description. When omitted, the best matching job from the dataset is used"
    )
    job_title: Optional[str] = Field(default=None, description="Title of the provided job description")


class PartialMatch(BaseModel):
    """A job skill that is missing but has related skills in the resume."""
    skill: str
    related_skills: List[str]


class SkillDetail(BaseModel):
    """Evidence for one extracted skill (where it was found, not how well it is known)."""
    skill: str
    category: str
    method: str = Field(description="alias, list_only, case_sensitive, context or llm")
    section: Optional[str] = Field(default=None, description="Resume section if a heading was detected")
    evidence: Optional[str] = Field(default=None, description="Short text snippet around the best mention")
    evidence_type: str = Field(description="skills_list, prose or llm_suggestion")
    mentions: int
    aliases: List[str] = []


class SkillInfo(BaseModel):
    """Information about an extracted skill."""
    skill: str
    category: Optional[str] = None


class CategorizedSkills(BaseModel):
    """Skills organized by category."""
    category: str
    skills: List[str]


class JobMatch(BaseModel):
    """Information about a matched job."""
    job_title: str
    job_description: str
    semantic_score: float
    skill_overlap_score: Optional[float] = None
    ats_score: Optional[float] = None
    source: str = Field(default="sample_dataset", description="'sample_dataset' (static jobs.csv, not live vacancies) or 'provided'")
    # Recommendation signals (Phase 4; absent in analyses saved earlier)
    matched_skills: Optional[List[str]] = Field(default=None, description="Job skills found in the resume")
    missing_skills: Optional[List[str]] = Field(default=None, description="Job skills not found in the resume")
    match_explanation: Optional[str] = Field(default=None, description="Plain-language reason for the recommendation")


class AnalyzeResumeData(BaseModel):
    """Resume analysis payload."""
    extracted_skills: List[str]
    categorized_skills: Dict[str, List[str]]
    skill_confidence: float
    skill_count: int
    extraction_method: str
    top_jobs: List[JobMatch]
    best_match: Optional[JobMatch] = None
    matched_skills: List[str]
    missing_skills: List[str]
    semantic_score: Optional[float] = None
    skill_overlap_score: Optional[float] = None
    ats_score: Optional[float] = None
    quality_report: Optional[Dict[str, Any]] = None
    partial_matches: List[PartialMatch] = []
    score_breakdown: Optional[Dict[str, Any]] = None
    explanation: List[str] = []
    job_source: str = Field(default="dataset", description="'provided' (user job description), 'dataset' (best sample job) or 'none'")
    retrieval_method: Optional[str] = Field(default=None, description="'faiss' (semantic) or 'tfidf' (keyword fallback) for top_jobs")
    semantic_method: Optional[str] = Field(default=None, description="'embedding' or 'tfidf' for semantic_score")
    scoring_version: Optional[str] = None
    job_data_note: Optional[str] = None
    skill_details: List[SkillDetail] = []
    extractor_version: Optional[str] = None
    vocabulary_version: Optional[str] = None


AnalyzeResumeResponse = AnalyzeResumeData


# ============================================================
# CANDIDATE RANKING MODELS
# ============================================================

class CandidateInput(BaseModel):
    """One candidate resume to rank."""
    candidate_id: str = Field(..., description="File name or any identifier chosen by the client")
    resume_text: str


class RankCandidatesRequest(BaseModel):
    """Request to rank several resumes against one job description."""
    job_description: str
    job_title: Optional[str] = None
    candidates: List[CandidateInput] = Field(..., min_length=1, max_length=50)
    enable_llm: bool = False


class CandidateRanking(BaseModel):
    """Ranking result for one candidate."""
    rank: int
    candidate_id: str
    ats_score: float
    semantic_score: float
    skill_overlap_score: float
    quality_score: float
    extracted_skills: List[str]
    matched_skills: List[str]
    missing_skills: List[str]
    partial_matches: List[PartialMatch] = []
    explanation: List[str] = []
    score_breakdown: Optional[Dict[str, Any]] = None


class RankCandidatesData(BaseModel):
    """Ranked candidates plus summary statistics."""
    job_title: str
    job_skills: List[str]
    candidates: List[CandidateRanking]
    summary: Dict[str, Any]
    semantic_method: Optional[str] = None
    scoring_version: Optional[str] = None
    extractor_version: Optional[str] = None
    vocabulary_version: Optional[str] = None
    tie_break: Optional[str] = None


RankCandidatesResponse = RankCandidatesData


# ============================================================
# RESUME FEEDBACK MODELS
# ============================================================

class ResumeFeedbackRequest(BaseModel):
    """Request for resume feedback."""
    resume_text: str
    resume_skills: List[str]
    job_title: Optional[str] = None
    job_description: Optional[str] = None
    missing_skills: List[str] = []


class ResumeFeedbackData(BaseModel):
    """Resume feedback payload."""
    feedback: str
    suggestions: List[str]


ResumeFeedbackResponse = ResumeFeedbackData


# ============================================================
# CAREER ROADMAP MODELS
# ============================================================

class CareerRoadmapRequest(BaseModel):
    """Request for career roadmap generation."""
    resume_skills: List[str]
    missing_skills: List[str]
    target_role: Optional[str] = None


class RoadmapMilestone(BaseModel):
    """A milestone in the career roadmap."""
    phase: str
    skills_to_learn: List[str]
    timeline: str
    resources: List[str]


class CareerRoadmapData(BaseModel):
    """Career roadmap payload."""
    target_role: str
    roadmap: str
    recommendations: List[str]


CareerRoadmapResponse = CareerRoadmapData


# ============================================================
# HEALTH CHECK MODELS
# ============================================================

class HealthCheckData(BaseModel):
    """Liveness payload: the process is running. Says nothing about dependencies."""
    status: str
    version: str


class ReadinessData(BaseModel):
    """Readiness payload: state of each dependency, checked rather than assumed."""
    status: str = Field(description="'ready', 'degraded' (fallbacks active) or 'not_ready'")
    version: str
    checks: Dict[str, Any]


HealthCheckResponse = HealthCheckData


# ============================================================
# ACCOUNTS AND SESSIONS (Phase 3)
# ============================================================

from datetime import datetime  # noqa: E402
from typing import Literal  # noqa: E402

from pydantic import field_validator  # noqa: E402

_EMAIL_PATTERN = r"^[^\s@]+@[^\s@]+\.[^\s@]+$"


class RegisterRequest(BaseModel):
    email: str = Field(..., max_length=320, pattern=_EMAIL_PATTERN)
    password: str = Field(..., min_length=10, max_length=128,
                          description="10-128 characters")
    display_name: str = Field(..., min_length=2, max_length=120)
    role: Literal["candidate", "recruiter"]
    organization: Optional[str] = Field(default=None, max_length=200)

    @field_validator("display_name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter your name")
        return value


class LoginRequest(BaseModel):
    email: str = Field(..., max_length=320)
    password: str = Field(..., max_length=128)


class AccountDeleteRequest(BaseModel):
    password: str = Field(..., max_length=128, description="Current password, to confirm deletion")


class UserOut(BaseModel):
    id: str
    email: str
    display_name: str
    role: str
    organization: Optional[str] = None
    target_role: Optional[str] = None
    created_at: datetime


class ProfileUpdate(BaseModel):
    """Profile fields the user may change. Omitted fields are unchanged; "" clears an optional field."""
    display_name: Optional[str] = Field(default=None, max_length=120)
    organization: Optional[str] = Field(default=None, max_length=200, description="Recruiters only")
    target_role: Optional[str] = Field(default=None, max_length=255, description="Candidates only")

    @field_validator("display_name")
    @classmethod
    def strip_display_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter your name")
        return value


class PasswordChange(BaseModel):
    current_password: str = Field(..., max_length=128)
    new_password: str = Field(..., min_length=10, max_length=128, description="10-128 characters")


# ============================================================
# RESUMES (Phase 3)
# ============================================================

class ResumeVersionOut(BaseModel):
    version_number: int
    original_filename: str
    file_size: int
    content_hash: str
    parse_status: str
    parser_version: str
    extraction_metadata: Dict[str, Any]
    created_at: datetime


class ResumeVersionDetail(ResumeVersionOut):
    extracted_text: str


class ResumeRename(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=255)


class ResumeOut(BaseModel):
    id: str
    display_name: str
    created_at: datetime
    updated_at: datetime
    latest_version: ResumeVersionOut
    version_count: int
    versions: List[ResumeVersionOut] = []


# ============================================================
# ANALYSES (Phase 3)
# ============================================================

class AnalysisCreateRequest(BaseModel):
    resume_id: str
    version_number: Optional[int] = Field(default=None, description="Defaults to the latest version")
    job_title: Optional[str] = Field(default=None, max_length=255)
    job_description: Optional[str] = Field(default=None, max_length=20000)


class AnalysisSummary(BaseModel):
    id: str
    created_at: datetime
    resume_id: str
    resume_name: str
    version_number: int
    job_title: Optional[str] = None
    job_source: str
    ats_score: Optional[float] = None
    scoring_version: str
    extractor_version: str
    vocabulary_version: str


class AnalysisOut(AnalysisSummary):
    job_description: Optional[str] = None
    result: AnalyzeResumeData


class ScoreDelta(BaseModel):
    first: Optional[float] = None
    second: Optional[float] = None
    change: Optional[float] = Field(default=None, description="second - first; null when either is missing")


class AnalysisComparison(BaseModel):
    """Two of the user's own analyses side by side ("first" is the older one)."""
    first: AnalysisSummary
    second: AnalysisSummary
    scores: Dict[str, ScoreDelta]
    skills_added: List[str] = Field(description="Skills found in the second analysis only")
    skills_removed: List[str] = Field(description="Skills found in the first analysis only")
    skills_in_both: List[str]
    missing_skills_first: List[str]
    missing_skills_second: List[str]
    same_job: bool = Field(description="Both analyses compared the resume with the same job")
    comparable: bool = Field(description="Same scoring version and same job: score changes are meaningful")
    warnings: List[str] = []


# ============================================================
# CONSENT (Phase 3: recorded and enforced; Phase 6 refines the UX)
# ============================================================

ConsentPurpose = Literal["gemini_resume_feedback", "gemini_career_roadmap"]


class ConsentUpdate(BaseModel):
    granted: bool
    policy_version: str = Field(..., max_length=40, description="Version of the notice the user saw")


class ConsentState(BaseModel):
    purpose: str
    provider: str
    granted: bool
    policy_version: Optional[str] = None
    current_policy_version: str
    decided_at: Optional[datetime] = None
    description: str


class AiFeedbackRequest(BaseModel):
    """Coach request for a stored analysis; the server loads the resume text."""
    analysis_id: str


class AiRoadmapRequest(BaseModel):
    analysis_id: str
    target_role: Optional[str] = Field(default=None, max_length=255)
