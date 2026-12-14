"""
Pydantic Models for TalentSync API

Request and response models for all API endpoints.
"""

from datetime import datetime
from typing import List, Dict, Any, Literal, Optional
from pydantic import BaseModel, Field

from backend.core.config import settings

# Bounds for client-supplied text (request bodies are also capped in size)
_RESUME_TEXT = settings.max_resume_text_chars
_JD_TEXT = 20000
_SKILLS = 200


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
    resume_text: str = Field(..., max_length=_RESUME_TEXT, description="Extracted text from resume")
    enable_llm: bool = Field(
        default=False,
        description="Reserved. Gemini skill extraction needs explicit user consent and is rejected by the API"
    )
    job_description: Optional[str] = Field(
        default=None, max_length=_JD_TEXT,
        description="Target job description. When omitted, the best matching job from the dataset is used"
    )
    job_title: Optional[str] = Field(default=None, max_length=255, description="Title of the provided job description")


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
    candidate_id: str = Field(..., max_length=255, description="File name or any identifier chosen by the client")
    resume_text: str = Field(..., max_length=_RESUME_TEXT)


class RankCandidatesRequest(BaseModel):
    """Request to rank several resumes against one job description."""
    job_description: str = Field(..., max_length=_JD_TEXT)
    job_title: Optional[str] = Field(default=None, max_length=255)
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
    resume_text: str = Field(..., max_length=_RESUME_TEXT)
    resume_skills: List[str] = Field(..., max_length=_SKILLS)
    job_title: Optional[str] = Field(default=None, max_length=255)
    job_description: Optional[str] = Field(default=None, max_length=_JD_TEXT)
    missing_skills: List[str] = Field(default=[], max_length=_SKILLS)


class ResumeFeedbackData(BaseModel):
    """Resume feedback payload. `structured` holds the validated Coach output (Phase 6)."""
    feedback: str
    suggestions: List[str]
    structured: Optional[Dict[str, Any]] = None
    model: Optional[str] = None
    prompt_version: Optional[str] = None
    generated_at: Optional[datetime] = None
    target: Optional[str] = None
    id: Optional[str] = None
    analysis_id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    progress: Optional[Dict[str, Any]] = None
    recommendation_items: Optional[List[Dict[str, Any]]] = None


ResumeFeedbackResponse = ResumeFeedbackData


# ============================================================
# CAREER ROADMAP MODELS
# ============================================================

class CareerRoadmapRequest(BaseModel):
    """Request for career roadmap generation."""
    resume_skills: List[str] = Field(..., max_length=_SKILLS)
    missing_skills: List[str] = Field(..., max_length=_SKILLS)
    target_role: Optional[str] = Field(default=None, max_length=255)


class RoadmapMilestone(BaseModel):
    """A milestone in the career roadmap."""
    phase: str
    skills_to_learn: List[str]
    timeline: str
    resources: List[str]


class CareerRoadmapData(BaseModel):
    """Career roadmap payload. `structured` holds the validated roadmap (Phase 6)."""
    target_role: str
    roadmap: str
    recommendations: List[str]
    structured: Optional[Dict[str, Any]] = None
    model: Optional[str] = None
    prompt_version: Optional[str] = None
    generated_at: Optional[datetime] = None
    id: Optional[str] = None
    analysis_id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    progress: Optional[Dict[str, Any]] = None


class ChecklistProgressUpdate(BaseModel):
    completed: bool


class MilestoneProgressUpdate(BaseModel):
    completed: bool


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
    status: str = Field(description="'ready', 'degraded' (fallbacks active: TF-IDF retrieval or NLTK corpora missing), 'unknown' or 'not_ready'")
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


class GoogleOnboardingRequest(BaseModel):
    role: Literal["candidate", "recruiter"]
    display_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    organization: Optional[str] = Field(default=None, max_length=200)

    @field_validator("display_name")
    @classmethod
    def strip_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter your name")
        return value


class GoogleLinkRequest(BaseModel):
    current_password: str = Field(..., max_length=128)


class GoogleAuthStatus(BaseModel):
    enabled: bool


class LoginRequest(BaseModel):
    email: str = Field(..., max_length=320)
    password: str = Field(..., max_length=128)


class AccountDeleteRequest(BaseModel):
    password: Optional[str] = Field(default=None, max_length=128, description="Current password for password accounts")


class UserOut(BaseModel):
    id: str
    email: str
    display_name: str
    role: str
    organization: Optional[str] = None
    target_role: Optional[str] = None
    has_password: bool = True
    google_linked: bool = False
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
    needs_review: bool = Field(default=False, description="Agreed to an older version of the notice")
    data_sent: List[str] = []
    data_not_sent: List[str] = []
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
    experience_level: Optional[Literal["beginner", "intermediate", "advanced"]] = None
    learning_goals: Optional[str] = Field(default=None, max_length=500)


class ConsentRecordOut(BaseModel):
    purpose: str
    provider: str
    decision: str
    policy_version: str
    created_at: datetime


# ============================================================
# RECRUITER JOBS AND SCREENING (Phase 5)
# ============================================================

JobStatus = Literal["draft", "open", "paused", "closed"]
WorkMode = Literal["onsite", "hybrid", "remote"]


def _clean_skill_list(values: Optional[List[str]]) -> Optional[List[str]]:
    """Trim, drop empties and duplicates (case-insensitive), keep order."""
    if values is None:
        return None
    seen, out = set(), []
    for value in values:
        value = (value or "").strip()
        if value and value.lower() not in seen and len(value) <= 120:
            seen.add(value.lower())
            out.append(value)
    return out


class JobParseRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=255)
    description: str = Field(..., min_length=1, max_length=20000)


class JobParseResult(BaseModel):
    """Suggestions only: the recruiter reviews and corrects them before saving."""
    title: Optional[str] = None
    required_skills: List[str]
    preferred_skills: List[str]
    responsibilities: List[str]
    min_experience_years: Optional[int] = None
    max_experience_years: Optional[int] = None
    experience_evidence: Optional[str] = None
    education: List[str]
    work_mode: Optional[str] = None
    location: Optional[str] = None
    role_level: Optional[str] = None
    method: str
    parser_version: str
    notes: List[str]


class JobFields(BaseModel):
    organization: Optional[str] = Field(default=None, max_length=200)
    description: Optional[str] = Field(default=None, max_length=20000)
    required_skills: Optional[List[str]] = Field(default=None, max_length=60)
    preferred_skills: Optional[List[str]] = Field(default=None, max_length=60)
    responsibilities: Optional[List[str]] = Field(default=None, max_length=30)
    min_experience_years: Optional[int] = Field(default=None, ge=0, le=50)
    max_experience_years: Optional[int] = Field(default=None, ge=0, le=50)
    role_level: Optional[str] = Field(default=None, max_length=40)
    location: Optional[str] = Field(default=None, max_length=200)
    work_mode: Optional[WorkMode] = None

    @field_validator("required_skills", "preferred_skills", "responsibilities")
    @classmethod
    def clean_lists(cls, value):
        return _clean_skill_list(value)


class JobCreate(JobFields):
    title: str = Field(..., max_length=255)
    status: Literal["draft", "open"] = "draft"
    extraction: Optional[Dict[str, Any]] = Field(default=None, description="The parser suggestions the recruiter started from")

    @field_validator("title")
    @classmethod
    def title_required(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter a job title")
        return value


class JobUpdate(JobFields):
    title: Optional[str] = Field(default=None, max_length=255)

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter a job title")
        return value


class JobStatusUpdate(BaseModel):
    status: JobStatus


class JobOut(BaseModel):
    id: str
    title: str
    organization: Optional[str] = None
    description: str
    required_skills: List[str]
    preferred_skills: List[str]
    responsibilities: List[str]
    min_experience_years: Optional[int] = None
    max_experience_years: Optional[int] = None
    role_level: Optional[str] = None
    location: Optional[str] = None
    work_mode: Optional[str] = None
    status: str
    requirements_version: int
    extraction: Dict[str, Any] = {}
    created_at: datetime
    updated_at: datetime
    closed_at: Optional[datetime] = None
    candidate_count: int = 0
    parsed_count: int = 0
    failed_count: int = 0
    stale_count: int = 0


class ScreeningCandidateOut(BaseModel):
    """One candidate row in a job's ranking (no resume text)."""
    id: str
    rank: Optional[int] = Field(default=None, description="Position among parsed candidates; null for failed files")
    label: str
    batch_id: str
    parse_status: str
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    ats_score: Optional[float] = None
    semantic_score: Optional[float] = None
    skill_overlap_score: Optional[float] = None
    quality_score: Optional[float] = None
    matched_skills: List[str] = []
    missing_skills: List[str] = []
    partial_matches: List[PartialMatch] = []
    preferred_matched: List[str] = []
    preferred_missing: List[str] = []
    warnings: List[str] = []
    extraction_status: Optional[str] = None
    quality_indicator: Optional[float] = None
    ocr_used: bool = False
    scoring_version: Optional[str] = None
    stale: bool = Field(default=False, description="Scored against an older version of the job requirements")
    created_at: datetime
    scored_at: Optional[datetime] = None


class ScreeningCandidateDetail(ScreeningCandidateOut):
    extracted_text: Optional[str] = None
    extraction_metadata: Dict[str, Any] = {}
    result: Optional[Dict[str, Any]] = None
    file_size: int = 0


class CandidateRankingList(BaseModel):
    job_id: str
    requirements_version: int
    scoring_version: str
    tie_break: str
    candidates: List[ScreeningCandidateOut]
    note: str


class BatchFileResult(BaseModel):
    label: str
    status: Literal["parsed", "failed", "duplicate"]
    candidate_id: Optional[str] = None
    error_code: Optional[str] = None
    message: Optional[str] = None
    warnings: List[str] = []


class ScreeningBatchOut(BaseModel):
    id: str
    job_id: str
    job_title: Optional[str] = None
    status: str
    file_count: int
    parsed_count: int
    failed_count: int
    duplicate_count: int
    created_at: datetime


class BatchUploadResult(BaseModel):
    batch: ScreeningBatchOut
    files: List[BatchFileResult]


class CandidateComparison(BaseModel):
    job_id: str
    candidates: List[ScreeningCandidateOut]
    required_skills: List[str]
    preferred_skills: List[str]
    required_coverage: Dict[str, Dict[str, str]] = Field(
        description="skill -> candidate id -> 'matched' | 'partial' | 'missing'")
    preferred_coverage: Dict[str, Dict[str, str]]
    warnings: List[str] = []


class SkillStat(BaseModel):
    skill: str
    count: int
    share: float = Field(description="count / parsed candidates, 0-1")


class JobAnalytics(BaseModel):
    job_id: str
    candidates_total: int
    parsed: int
    failed: int
    stale: int
    sample_size_note: str
    score_distribution: List[Dict[str, Any]] = Field(description="Buckets of ATS score among parsed candidates")
    average_ats_score: Optional[float] = None
    median_ats_score: Optional[float] = None
    required_skill_coverage: List[SkillStat]
    common_matched_skills: List[SkillStat]
    common_missing_skills: List[SkillStat]
    failure_reasons: Dict[str, int]
