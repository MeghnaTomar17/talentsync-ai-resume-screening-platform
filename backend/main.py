"""
TalentSync FastAPI Backend

REST API for resume analysis, job matching, and career intelligence.
"""

import os
from time import perf_counter

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from backend.core.config import settings
from backend.core.exceptions import FileUploadError, register_exception_handlers
from backend.core.logger import logger
from backend.core.responses import APIResponse, build_response, start_timer
from backend.models import (
    ResumeUploadResponse,
    AnalyzeResumeRequest,
    AnalyzeResumeResponse,
    ResumeFeedbackRequest,
    ResumeFeedbackResponse,
    CareerRoadmapRequest,
    CareerRoadmapResponse,
    HealthCheckResponse,
    ReadinessData,
    RankCandidatesRequest,
    RankCandidatesResponse,
)

from backend.services import (
    ResumeService,
    SkillService,
    RetrievalService,
    ATSService,
    FeedbackService,
    RoadmapService,
    AnalysisService,
)
from backend.services.analysis_service import reject_llm_extraction

# Initialize FastAPI app
app = FastAPI(
    title=settings.app_name,
    description=settings.app_description,
    version=settings.app_version
)

# CORS: explicit origins only (settings.cors_origins); credentials are needed
# for the session cookie, so a wildcard origin must never be used.
if "*" in settings.cors_origins:
    raise RuntimeError("CORS_ORIGINS must list explicit origins; '*' is not allowed with credentials")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Requested-With"],
)

register_exception_handlers(app)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    request.state.start_time = perf_counter()
    response = await call_next(request)
    processing_time = round(perf_counter() - request.state.start_time, 4)
    logger.info(
        "request method=%s path=%s status=%s processing_time=%s",
        request.method,
        request.url.path,
        response.status_code,
        processing_time,
    )
    return response

# Initialize services
resume_service = ResumeService(upload_dir=settings.upload_dir)
skill_service = SkillService()
retrieval_service = RetrievalService(index_dir=settings.faiss_index_dir)
ats_service = ATSService()
feedback_service = FeedbackService()
roadmap_service = RoadmapService()
analysis_service = AnalysisService(skill_service, retrieval_service, ats_service)


async def read_upload(file: UploadFile) -> bytes:
    """Read an upload without accepting more than the configured limit."""
    # The filename and declared content type are hints only; the PDF
    # signature and structure are checked in ResumeService.validate().
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise FileUploadError(
            f"The file is larger than the {settings.max_upload_mb} MB limit.",
            status_code=413, code="file_too_large",
        )
    return content


# ============================================================
# HEALTH AND READINESS
# ============================================================

@app.get("/health", response_model=APIResponse[HealthCheckResponse])
async def health_check():
    """
    Liveness: the API process is running.

    Deliberately checks nothing else; use /ready for dependency state.
    """
    start_time = start_timer()
    data = HealthCheckResponse(status="alive", version=settings.app_version)
    return build_response(success=True, message="API is running", data=data, start_time=start_time)


def readiness_checks(check: bool) -> dict:
    """Dependency state. Extended by later phases (database, authentication)."""
    gemini_ready = bool(settings.gemini_api_key or os.getenv("GEMINI_API_KEY"))
    return {
        "retrieval": retrieval_service.status(check=check),
        "gemini": "configured" if gemini_ready else "not_configured",
        "resume_parsing": "available",
        "skill_extraction": skill_service.versions(),
    }


@app.get("/ready", response_model=APIResponse[ReadinessData])
async def readiness(check: bool = False):
    """
    Readiness: state of each dependency.

    With ?check=true the FAISS probe and index validation run now (first
    call can take several seconds); otherwise the last known state is shown
    ("not_checked" / "not_loaded" until first use). The embedding model is
    reported as loaded only after it was actually loaded.
    """
    start_time = start_timer()
    checks = readiness_checks(check)
    retrieval = checks["retrieval"]
    if retrieval["active_mode"] == "faiss":
        status = "ready"
    elif retrieval["active_mode"] == "tfidf" and retrieval["jobs_dataset"] == "present":
        status = "degraded"
    elif retrieval["active_mode"] == "unknown":
        status = "unknown"
    else:
        status = "not_ready"
    if checks.get("database", {}).get("status", "ok") != "ok":
        status = "not_ready"
    data = ReadinessData(status=status, version=settings.app_version, checks=checks)
    return build_response(success=True, message=f"Readiness: {status}", data=data, start_time=start_time)


# ============================================================
# RESUME UPLOAD & PARSING
# ============================================================

@app.post("/upload_resume", response_model=APIResponse[ResumeUploadResponse])
async def upload_resume(file: UploadFile = File(...), enable_ocr: bool = True):
    """
    Upload and parse a resume PDF (not stored).

    Errors (error_code): empty_file, file_too_large,
    not_a_pdf, pdf_corrupted, pdf_encrypted, pdf_no_pages,
    pdf_too_many_pages (4xx), pdf_no_text (422).
    """
    start_time = start_timer()
    file_content = await read_upload(file)
    result = resume_service.process_uploaded_resume(file_content, enable_ocr=enable_ocr)

    data = ResumeUploadResponse(
        resume_id=None,
        resume_text=result["text"],
        cleaned_text=result["cleaned_text"],
        extraction_metadata=result["extraction_metadata"]
    )
    return build_response(success=True, message="Resume parsed successfully", data=data, start_time=start_time)


# ============================================================
# RESUME ANALYSIS
# ============================================================

@app.post("/analyze_resume", response_model=APIResponse[AnalyzeResumeResponse])
async def analyze_resume(request: AnalyzeResumeRequest):
    """
    Analyze resume text: skills, sample-job recommendations and ATS score.

    With a job description the resume is scored against it; otherwise
    against the best matching sample job. Nothing is stored.
    """
    start_time = start_timer()
    reject_llm_extraction(request.enable_llm)
    payload = analysis_service.analyze(request.resume_text, request.job_description, request.job_title)
    data = AnalyzeResumeResponse(**payload)
    message = "Resume analyzed successfully" if payload["ats_score"] is not None else "No jobs found for analysis"
    return build_response(success=True, message=message, data=data, start_time=start_time)


# ============================================================
# CANDIDATE RANKING
# ============================================================

@app.post("/rank_candidates", response_model=APIResponse[RankCandidatesResponse])
async def rank_candidates(request: RankCandidatesRequest):
    """
    Rank several resumes against one job description.

    Uses the same scoring as /analyze_resume. Ties are broken
    deterministically (see `tie_break` in the response).
    """
    start_time = start_timer()
    reject_llm_extraction(request.enable_llm)
    payload = analysis_service.rank(
        request.job_description,
        [c.model_dump() for c in request.candidates],
        job_title=request.job_title,
    )
    data = RankCandidatesResponse(**payload)
    return build_response(success=True, message="Candidates ranked successfully", data=data, start_time=start_time)


# ============================================================
# RESUME FEEDBACK
# ============================================================

@app.post("/resume_feedback", response_model=APIResponse[ResumeFeedbackResponse])
async def get_resume_feedback(request: ResumeFeedbackRequest):
    """Get AI-powered resume feedback using Gemini."""
    start_time = start_timer()
    result = feedback_service.generate_feedback(
        request.resume_text,
        request.resume_skills,
        request.job_title,
        request.job_description,
        missing_skills=request.missing_skills
    )

    data = ResumeFeedbackResponse(
        feedback=result["feedback"],
        suggestions=result["suggestions"]
    )
    return build_response(success=True, message="Feedback generated successfully", data=data, start_time=start_time)


# ============================================================
# CAREER ROADMAP
# ============================================================

@app.post("/career_roadmap", response_model=APIResponse[CareerRoadmapResponse])
async def get_career_roadmap(request: CareerRoadmapRequest):
    """Generate a career roadmap using Gemini."""
    start_time = start_timer()
    result = roadmap_service.generate_roadmap(
        request.resume_skills,
        request.missing_skills,
        request.target_role
    )

    data = CareerRoadmapResponse(
        target_role=result["target_role"],
        roadmap=result["roadmap"],
        recommendations=result["recommendations"]
    )
    return build_response(success=True, message="Roadmap generated successfully", data=data, start_time=start_time)


# ============================================================
# ROOT ENDPOINT
# ============================================================

@app.get("/")
async def root():
    """Root endpoint with API information."""
    start_time = start_timer()
    data = {
        "name": "TalentSync API",
        "version": settings.app_version,
        "description": settings.app_description,
        "endpoints": {
            "health": "GET /health",
            "ready": "GET /ready",
            "upload_resume": "POST /upload_resume",
            "analyze_resume": "POST /analyze_resume",
            "resume_feedback": "POST /resume_feedback",
            "career_roadmap": "POST /career_roadmap",
            "rank_candidates": "POST /rank_candidates"
        }
    }
    return build_response(success=True, message="TalentSync API is running", data=data, start_time=start_time)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.api_host, port=settings.api_port)
