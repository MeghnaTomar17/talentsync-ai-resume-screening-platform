"""
Resume Service

Validates uploaded PDFs, extracts text with the multi-layer extraction
pipeline and describes extraction quality in plain language.
"""

import hashlib
import sys
import uuid
from pathlib import Path
from time import perf_counter
from typing import Any, Dict, List

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))

from backend.core.config import settings
from backend.core.exceptions import ExtractionError, FileUploadError
from backend.core.logger import logger
from pdf_parser.pdf_inspector import PDFValidationError, inspect_pdf, validate_pdf_bytes
from pdf_parser.pdf_reader import extract_text_from_pdf
from preprocessing.text_cleaner import advanced_clean_text

PARSER_PIPELINE_VERSION = "pdf-2.0.0"

# Below this many words the extraction is treated as partial
_MIN_WORDS = 80


class ResumeService:
    """Service for resume validation, parsing and text extraction."""

    def __init__(self, upload_dir: str = settings.upload_dir):
        """
        Args:
            upload_dir: Private working directory for uploads being parsed.
                        Must not be served publicly.
        """
        self.upload_dir = Path(upload_dir)
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    def validate(self, file_content: bytes) -> int:
        """Validate PDF bytes; return the page count or raise FileUploadError."""
        try:
            return validate_pdf_bytes(file_content, settings.max_upload_bytes, settings.max_pdf_pages)
        except PDFValidationError as exc:
            raise FileUploadError(exc.message, status_code=exc.status_code, code=exc.code)

    def save_uploaded_file(self, file_content: bytes) -> Path:
        """
        Write the upload under a generated name.

        The client filename is never used for the path (path traversal) and
        is not logged (it often contains the candidate's name).
        """
        saved_path = self.upload_dir / f"{uuid.uuid4().hex}.pdf"
        saved_path.write_bytes(file_content)
        return saved_path

    def parse_resume(self, file_path: str, enable_ocr: bool = True) -> Dict[str, Any]:
        """
        Extract text and build extraction metadata.

        Raises ExtractionError when no usable text was extracted, so a failed
        parse is never reported as a success.
        """
        start_time = perf_counter()
        layout = inspect_pdf(str(file_path))
        extraction = extract_text_from_pdf(
            str(file_path), enable_ocr=enable_ocr, max_ocr_pages=settings.max_ocr_pages,
            ocr_time_budget_seconds=settings.ocr_time_budget_seconds,
        )
        extraction_time = round(perf_counter() - start_time, 4)
        text = extraction.get("text") or ""
        word_count = len(text.split())

        logger.info(
            "resume_parsed parser=%s quality=%s ocr_used=%s pages=%s words=%s extraction_time=%s",
            extraction.get("parser_used"),
            extraction.get("confidence"),
            extraction.get("ocr_used"),
            layout["page_count"],
            word_count,
            extraction_time,
        )

        if not extraction.get("success") or not text.strip():
            ocr_attempted = any(r["parser"].lower() == "easyocr" for r in extraction.get("all_results", []))
            if layout["pages_without_text"] and not enable_ocr:
                message = ("No text layer was found; this looks like a scanned PDF. "
                           "Enable OCR or upload a text-based PDF.")
            elif layout["pages_without_text"] and ocr_attempted:
                message = ("This looks like a scanned PDF and OCR could not read it. "
                           "Upload a text-based PDF or a clearer scan.")
            else:
                message = "No text could be extracted from this PDF. Upload a text-based PDF."
            raise ExtractionError(message)

        warnings, recommendations = self._describe(layout, extraction, word_count, enable_ocr)
        return {
            "text": text,
            "cleaned_text": advanced_clean_text(text),
            "extraction_metadata": {
                "parser_used": extraction.get("parser_used"),
                # Heuristic 0-100 indicator from pdf_parser/quality_evaluator.py,
                # not a calibrated probability. "confidence" kept for older clients.
                "quality_indicator": extraction.get("confidence"),
                "confidence": extraction.get("confidence"),
                "ocr_used": extraction.get("ocr_used", False),
                "fallback_count": extraction.get("fallback_count"),
                "success": True,
                "extraction_status": "partial" if warnings else "ok",
                "extraction_time": extraction_time,
                "page_count": layout["page_count"],
                "pages_without_text": layout["pages_without_text"],
                "character_count": len(text),
                "word_count": word_count,
                "warnings": warnings,
                "recommendations": recommendations,
                "parser_version": PARSER_PIPELINE_VERSION,
            },
        }

    def _describe(self, layout, extraction, word_count, enable_ocr):
        """Plain-language warnings and recommendations."""
        warnings: List[str] = []
        recommendations: List[str] = []
        if layout["pages_without_text"]:
            pages = ", ".join(str(p) for p in layout["pages_without_text"])
            if extraction.get("ocr_used"):
                warnings.append(f"Page(s) {pages} had no text layer and were read with OCR; some text may be wrong.")
            else:
                warnings.append(f"Page(s) {pages} have no text layer (scanned image); their text was not extracted.")
            recommendations.append("Upload a text-based PDF (exported from Word or Google Docs) instead of a scan.")
            if not enable_ocr:
                recommendations.append("Or enable OCR to read scanned pages.")
            if extraction.get("ocr_used") and layout["page_count"] > settings.max_ocr_pages:
                warnings.append(f"OCR is limited to the first {settings.max_ocr_pages} pages.")
            if extraction.get("ocr_time_budget_exhausted"):
                warnings.append("OCR took too long; later pages were not read.")
        elif extraction.get("ocr_used"):
            warnings.append("Text was read with OCR; some words may be wrong.")
            recommendations.append("Upload a text-based PDF for the most accurate results.")
        if layout["multi_column_pages"]:
            warnings.append("Multi-column layout detected: text from different columns may be mixed.")
            recommendations.append("A single-column resume is read more reliably.")
        if word_count < _MIN_WORDS:
            warnings.append(f"Only {word_count} words were extracted; some text may be missing.")
            recommendations.append("Check that the PDF is not an image and that all pages were uploaded.")
        return warnings, recommendations

    def process_uploaded_resume(self, file_content: bytes, filename: str = "",
                                enable_ocr: bool = True) -> Dict[str, Any]:
        """
        Validate, save temporarily, parse and delete an uploaded resume.

        Returns the parse result plus "content_hash" (SHA-256 of the file).
        """
        page_count = self.validate(file_content)
        content_hash = hashlib.sha256(file_content).hexdigest()
        file_path = self.save_uploaded_file(file_content)
        logger.info("resume_received bytes=%s pages=%s sha256_prefix=%s", len(file_content), page_count, content_hash[:12])
        try:
            parsed_result = self.parse_resume(str(file_path), enable_ocr=enable_ocr)
        finally:
            # Resumes contain personal data: do not keep the working copy
            try:
                file_path.unlink(missing_ok=True)
            except OSError as exc:
                logger.warning("resume_file_delete_failed error=%s", type(exc).__name__)
        parsed_result["content_hash"] = content_hash
        return parsed_result
