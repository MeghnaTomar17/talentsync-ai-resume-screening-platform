"""
TalentSync FastAPI Backend

REST API for resume analysis, job matching, and career intelligence.
"""

import uuid
import secrets
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from fastapi import Depends, FastAPI, File, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.auth import CSRF_HEADER, SAFE_METHODS, get_current_user, rate_limit, require_candidate, require_recruiter
from backend.core.config import settings
from backend.core.exceptions import register_exception_handlers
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

from backend.db.models import User
from backend.db.session import get_db
from backend.routers import analyses as analyses_router
from backend.routers import auth as auth_router
from backend.routers import consents as consents_router
from backend.routers import jobs as jobs_router
from backend.routers import google_auth as google_auth_router
from backend.routers import resumes as resumes_router
from backend.services.analysis_service import reject_llm_extraction

ROOT = Path(__file__).resolve().parent.parent

# Production refuses to start with unsafe settings instead of running insecurely
if settings.is_production and settings.production_problems():
    raise RuntimeError("Unsafe production configuration: " + "; ".join(settings.production_problems()))

# Initialize FastAPI app (interactive API docs only outside production)
app = FastAPI(
    title=settings.app_name,
    description=settings.app_description,
    version=settings.app_version,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)

register_exception_handlers(app)

app.include_router(auth_router.router)
app.include_router(google_auth_router.router)
app.include_router(resumes_router.router)
app.include_router(analyses_router.router)
app.include_router(consents_router.router)
app.include_router(jobs_router.router)


def _error_json(status_code: int, message: str, error_code: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={
        "success": False, "message": message, "data": None,
        "error_code": error_code, "processing_time": 0.0,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


# API responses are data, never pages: no framing, no MIME sniffing, no
# referrer, and no caching of personal data by browsers or proxies.
_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-site",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}
_DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")


@app.middleware("http")
async def limit_body_size(request: Request, call_next):
    """
    Reject oversized bodies (by Content-Length) before they are read.
    JSON bodies: MAX_JSON_BODY_BYTES. Multipart uploads: one full batch of
    PDFs at the per-file limit, plus form overhead; each file is also
    checked individually (read_upload). Chunked bodies without a length must
    be capped by the reverse proxy in production (docs/DEPLOYMENT.md).
    """
    if request.method not in SAFE_METHODS:
        length = request.headers.get("content-length")
        if length and length.isdigit():
            if request.headers.get("content-type", "").startswith("multipart/form-data"):
                limit = settings.max_batch_files * settings.max_upload_bytes + 1_048_576
            else:
                limit = settings.max_json_body_bytes
            if int(length) > limit:
                return _error_json(413, "The request is too large.", "request_too_large")
    return await call_next(request)


@app.middleware("http")
async def require_csrf_header(request: Request, call_next):
    """
    State-changing requests must carry X-Requested-With. Browsers cannot add
    a custom header to a cross-site form post without a CORS preflight, and
    CORS only allows the configured origins, so a malicious site cannot use
    the signed-in session cookie (defence in depth on top of SameSite=Lax).
    """
    if request.method not in SAFE_METHODS and not request.headers.get(CSRF_HEADER):
        return _error_json(403, "Missing X-Requested-With header", "csrf_header_missing")
    return await call_next(request)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """
    One log line per request. The X-Request-ID response header matches the
    request_id in the logs, so a reported problem can be found in the log
    without the user sending any resume content.
    """
    request.state.start_time = perf_counter()
    request.state.request_id = uuid.uuid4().hex[:16]
    response = await call_next(request)
    processing_time = round(perf_counter() - request.state.start_time, 4)
    response.headers["X-Request-ID"] = request.state.request_id
    logger.info(
        "request id=%s method=%s path=%s status=%s processing_time=%s",
        request.state.request_id,
        request.method,
        request.url.path,
        response.status_code,
        processing_time,
    )
    return response


# Added after the checks above, so it wraps them and its headers are on their rejections too
@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    for name, value in _SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    if not request.url.path.startswith(_DOCS_PATHS):
        # The Swagger page needs scripts; every other response is JSON or a file
        response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        response.headers.setdefault("Cache-Control", "no-store")
    if settings.session_cookie_secure:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    return response


# CORS is added last, so it is the outermost layer: the browser can read every
# response, including early rejections (413/403) from the middleware above.
# Explicit origins only (settings.cors_origins); credentials are needed
# for the session cookie, so a wildcard origin must never be used.
if "*" in settings.cors_origins:
    raise RuntimeError("CORS_ORIGINS must list explicit origins; '*' is not allowed with credentials")
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.google_oauth_session_secret or secrets.token_urlsafe(48),
    session_cookie="ts_google_oauth",
    max_age=600,
    same_site="lax",
    https_only=settings.session_cookie_secure,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Requested-With"],
    expose_headers=["X-Request-ID"],
)


# Shared service instances (see backend/container.py)
from backend.container import (  # noqa: E402
    analysis_service,
    ats_service,
    feedback_service,
    read_upload,
    resume_service,
    retrieval_service,
    roadmap_service,
    skill_service,
)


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


def database_check(db: Session) -> dict:
    """Connect, and confirm the schema is at the latest migration."""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        return {"status": "unavailable", "reason": type(exc).__name__}
    try:
        from alembic.script import ScriptDirectory
        from alembic.config import Config
        head = ScriptDirectory.from_config(Config(str(ROOT / "alembic.ini"))).get_current_head()
        current = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except Exception:
        return {"status": "not_migrated", "reason": "Run: alembic upgrade head"}
    if current != head:
        return {"status": "not_migrated", "current": current, "head": head, "reason": "Run: alembic upgrade head"}
    return {"status": "ok", "revision": current}


def text_cleaning_check() -> dict:
    """The job index was built with NLTK cleaning; without the corpora retrieval is degraded."""
    from preprocessing.text_cleaner import cleaning_mode
    mode = cleaning_mode()
    if mode == "nltk":
        return {"mode": mode, "matches_index": True}
    return {"mode": mode, "matches_index": False,
            "reason": "Run: python -m nltk.downloader stopwords wordnet (then restart the API)"}


def readiness_checks(check: bool, db: Session) -> dict:
    """Dependency state, checked rather than assumed."""
    from backend.services.gemini_client import is_configured
    gemini_ready = is_configured()
    return {
        "database": database_check(db),
        "retrieval": retrieval_service.status(check=check),
        "gemini": "configured" if gemini_ready else "not_configured",
        "resume_parsing": "available",
        "skill_extraction": skill_service.versions(),
        "text_cleaning": text_cleaning_check(),
    }


@app.get("/ready", response_model=APIResponse[ReadinessData])
def readiness(check: bool = False, db: Session = Depends(get_db)):
    """
    Readiness: state of each dependency.

    With ?check=true the FAISS probe and index validation run now (first
    call can take several seconds); otherwise the last known state is shown
    ("not_checked" / "not_loaded" until first use). The embedding model is
    reported as loaded only after it was actually loaded.
    """
    start_time = start_timer()
    checks = readiness_checks(check, db)
    retrieval = checks["retrieval"]
    if retrieval["active_mode"] == "faiss" and checks["text_cleaning"]["matches_index"]:
        status = "ready"
    elif retrieval["active_mode"] == "faiss":
        status = "degraded"
    elif retrieval["active_mode"] == "tfidf" and retrieval["jobs_dataset"] == "present":
        status = "degraded"
    elif retrieval["active_mode"] == "unknown":
        status = "unknown"
    else:
        status = "not_ready"
    if checks["database"]["status"] != "ok":
        status = "not_ready"
    data = ReadinessData(status=status, version=settings.app_version, checks=checks)
    return build_response(success=True, message=f"Readiness: {status}", data=data, start_time=start_time)


# ============================================================
# RESUME UPLOAD & PARSING
# ============================================================

@app.post("/upload_resume", response_model=APIResponse[ResumeUploadResponse],
          dependencies=[Depends(rate_limit("upload", "rate_limit_upload_per_minute"))])
async def upload_resume(file: UploadFile = File(...), enable_ocr: bool = True,
                        user: User = Depends(get_current_user)):
    """
    Parse a resume PDF without storing it (any signed-in user; used by the
    recruiter screening page). Candidates store resumes with POST /resumes.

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

@app.post("/analyze_resume", response_model=APIResponse[AnalyzeResumeResponse],
          dependencies=[Depends(rate_limit("analysis", "rate_limit_analysis_per_minute"))])
def analyze_resume(request: AnalyzeResumeRequest, user: User = Depends(get_current_user)):
    """
    Analyze resume text: skills, sample-job recommendations and ATS score.

    With a job description the resume is scored against it; otherwise
    against the best matching sample job. Nothing is stored (candidates
    save analyses with POST /analyses).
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

@app.post("/rank_candidates", response_model=APIResponse[RankCandidatesResponse],
          dependencies=[Depends(rate_limit("analysis", "rate_limit_analysis_per_minute"))])
def rank_candidates(request: RankCandidatesRequest, user: User = Depends(require_recruiter)):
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

@app.post("/resume_feedback", response_model=APIResponse[ResumeFeedbackResponse],
          dependencies=[Depends(rate_limit("ai", "rate_limit_ai_per_minute"))])
def get_resume_feedback(request: ResumeFeedbackRequest, user: User = Depends(require_candidate),
                        db: Session = Depends(get_db)):
    """
    Legacy stateless Gemini feedback for text sent by the client.
    Requires consent like POST /ai/resume_feedback (which the React app uses).
    """
    start_time = start_timer()
    consents_router.require_consent(db, user, "gemini_resume_feedback")
    consents_router.enforce_daily_ai_limit(db, user)
    consents_router.record_ai_request(db, user, "gemini_feedback_requested", None, "legacy")
    result = feedback_service.generate_feedback(
        request.resume_text,
        request.resume_skills,
        request.job_title,
        request.job_description,
        missing_skills=request.missing_skills
    )

    data = ResumeFeedbackResponse(**result)
    return build_response(success=True, message="Feedback generated successfully", data=data, start_time=start_time)


# ============================================================
# CAREER ROADMAP
# ============================================================

@app.post("/career_roadmap", response_model=APIResponse[CareerRoadmapResponse],
          dependencies=[Depends(rate_limit("ai", "rate_limit_ai_per_minute"))])
def get_career_roadmap(request: CareerRoadmapRequest, user: User = Depends(require_candidate),
                       db: Session = Depends(get_db)):
    """
    Legacy stateless Gemini roadmap. Requires consent like
    POST /ai/career_roadmap (which the React app uses).
    """
    start_time = start_timer()
    consents_router.require_consent(db, user, "gemini_career_roadmap")
    consents_router.enforce_daily_ai_limit(db, user)
    consents_router.record_ai_request(db, user, "gemini_roadmap_requested", None, "legacy")
    result = roadmap_service.generate_roadmap(
        request.resume_skills,
        request.missing_skills,
        request.target_role
    )

    data = CareerRoadmapResponse(**result)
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
            "rank_candidates": "POST /rank_candidates",
            "jobs": "GET/POST /jobs (recruiter)",
            "docs": "GET /docs"
        }
    }
    return build_response(success=True, message="TalentSync API is running", data=data, start_time=start_time)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.api_host, port=settings.api_port)
