"""
Shared service instances.

Created once per process and imported by backend/main.py and the routers,
so every route uses the same services (and the same loaded models/index).
"""

from fastapi import UploadFile

from backend.core.config import settings
from backend.core.exceptions import FileUploadError
from backend.services import (
    AnalysisService,
    ATSService,
    FeedbackService,
    ResumeService,
    RetrievalService,
    RoadmapService,
    SkillService,
)

resume_service = ResumeService(upload_dir=settings.upload_dir)
skill_service = SkillService()
retrieval_service = RetrievalService(index_dir=settings.faiss_index_dir)
ats_service = ATSService()
feedback_service = FeedbackService()
roadmap_service = RoadmapService()
analysis_service = AnalysisService(skill_service, retrieval_service, ats_service)


async def read_upload(file: UploadFile) -> bytes:
    """
    Read an upload without accepting more than the configured limit.

    The filename and declared content type are hints only; the PDF
    signature and structure are checked in ResumeService.validate().
    """
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise FileUploadError(
            f"The file is larger than the {settings.max_upload_mb} MB limit.",
            status_code=413, code="file_too_large",
        )
    return content
