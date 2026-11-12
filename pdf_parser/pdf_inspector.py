"""
PDF validation and layout inspection.

Runs before any parser so that non-PDF files, encrypted or corrupted PDFs
and oversized documents are rejected with a clear error code instead of
being "parsed successfully" into empty text.

The checks are heuristics about the file, not about its content quality:
- validate_pdf_bytes(): signature, size, open-ability, encryption, page limit
- inspect_pdf(): per-page text layer and a simple multi-column indicator
"""

from typing import Any, Dict

import fitz  # PyMuPDF


class PDFValidationError(Exception):
    """A PDF that cannot or must not be processed. `code` is stable for clients."""

    def __init__(self, code: str, message: str, status_code: int = 400):
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


# The PDF header must appear within the first 1024 bytes (PDF 1.7, 7.5.2)
_HEADER_SEARCH_BYTES = 1024


def validate_pdf_bytes(content: bytes, max_bytes: int, max_pages: int) -> int:
    """
    Validate an uploaded PDF and return its page count.

    Raises PDFValidationError with one of the codes:
    empty_file, file_too_large, not_a_pdf, pdf_corrupted, pdf_encrypted,
    pdf_no_pages, pdf_too_many_pages.
    """
    if not content:
        raise PDFValidationError("empty_file", "The uploaded file is empty.")
    if len(content) > max_bytes:
        raise PDFValidationError(
            "file_too_large",
            f"The file is larger than the {max_bytes // (1024 * 1024)} MB limit.",
            status_code=413,
        )
    if b"%PDF-" not in content[:_HEADER_SEARCH_BYTES]:
        raise PDFValidationError(
            "not_a_pdf",
            "This file is not a PDF (the file content does not start with a PDF header).",
            status_code=415,
        )

    try:
        doc = fitz.open(stream=content, filetype="pdf")
    except Exception:
        raise PDFValidationError("pdf_corrupted", "The PDF appears to be damaged and cannot be opened.")

    try:
        if doc.needs_pass:
            raise PDFValidationError(
                "pdf_encrypted",
                "The PDF is password-protected. Remove the password and upload it again.",
            )
        page_count = doc.page_count
    finally:
        doc.close()

    if page_count == 0:
        raise PDFValidationError("pdf_no_pages", "The PDF has no pages.")
    if page_count > max_pages:
        raise PDFValidationError(
            "pdf_too_many_pages",
            f"The PDF has {page_count} pages; the limit is {max_pages}. Upload a shorter resume.",
        )
    return page_count


def inspect_pdf(pdf_path: str) -> Dict[str, Any]:
    """
    Describe the PDF's text layer and layout.

    Returns page_count, pages_without_text (likely scanned/image-only pages)
    and multi_column_pages (pages whose text blocks form two separate
    columns; text from such pages may be read in a mixed order).
    """
    doc = fitz.open(pdf_path)
    try:
        pages_without_text = []
        multi_column_pages = []
        for number, page in enumerate(doc, start=1):
            if not page.get_text("text").strip():
                pages_without_text.append(number)
                continue
            if _looks_multi_column(page):
                multi_column_pages.append(number)
        return {
            "page_count": doc.page_count,
            "pages_without_text": pages_without_text,
            "multi_column_pages": multi_column_pages,
        }
    finally:
        doc.close()


def _looks_multi_column(page) -> bool:
    """
    Heuristic: at least three substantial text blocks start in the left
    40 % of the page and at least three start in the right half.
    """
    width = page.rect.width or 1
    left = right = 0
    for block in page.get_text("blocks"):
        x0, _, x1, _, text = block[:5]
        if len(str(text).strip()) < 20 or (x1 - x0) > width * 0.6:
            continue
        if x0 < width * 0.4:
            left += 1
        elif x0 >= width * 0.5:
            right += 1
    return left >= 3 and right >= 3
