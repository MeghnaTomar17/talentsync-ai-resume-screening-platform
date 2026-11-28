"""
EasyOCR Parser

OCR-based fallback parser for image-based or scanned PDFs.
Uses EasyOCR to extract text from images when traditional parsers fail.
"""

import time

import numpy as np
from typing import Dict, Any
import fitz  # PyMuPDF for page-to-image conversion

# A page is rendered at most this many pixels on its longest side. A PDF can
# declare huge page sizes; rendering those at full size would need gigabytes
# of memory. 2000 px is about 180 dpi for an A4/Letter page (enough for OCR).
MAX_RENDER_SIDE_PX = 2000


def page_matrix(page) -> "fitz.Matrix":
    """Scale so that the rendered page fits MAX_RENDER_SIDE_PX (never enlarge)."""
    longest = max(page.rect.width, page.rect.height, 1.0)
    zoom = min(1.0, MAX_RENDER_SIDE_PX / longest)
    return fitz.Matrix(zoom, zoom)


# Initialize EasyOCR reader (lazy loading)
_ocr_reader = None


def get_ocr_reader():
    """
    Lazy load EasyOCR reader to avoid startup overhead.
    """
    global _ocr_reader
    if _ocr_reader is None:
        # Imported here so the text parsers keep working (and OCR can be
        # disabled) on machines where EasyOCR/torch is not installed.
        import easyocr

        # Initialize with English language
        _ocr_reader = easyocr.Reader(['en'], gpu=False)
    return _ocr_reader


def extract_text_with_ocr(pdf_path: str, max_pages: int = None,
                          time_budget_seconds: float = None) -> Dict[str, Any]:
    """
    Extract text from PDF using OCR (EasyOCR).
    Converts each page to an image and performs OCR.
    
    Args:
        pdf_path: Path to PDF file
        max_pages: OCR at most this many pages (OCR is slow; None = all)
        time_budget_seconds: start no new page after this many seconds
            (a page already being read is finished; None = no budget)
        
    Returns:
        Dictionary containing:
        - text: Extracted text
        - page_count: Number of pages
        - parser: Parser identifier
        - ocr_used: Boolean indicating OCR was used
    """
    try:
        reader = get_ocr_reader()
        doc = fitz.open(pdf_path)
        text_parts = []
        started = time.monotonic()
        budget_exhausted = False

        for page_num, page in enumerate(doc):
            if max_pages is not None and page_num >= max_pages:
                break
            if time_budget_seconds is not None and time.monotonic() - started > time_budget_seconds:
                budget_exhausted = True
                break
            # Convert page to image (size-capped, see MAX_RENDER_SIDE_PX)
            pix = page.get_pixmap(matrix=page_matrix(page))
            img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                (pix.height, pix.width, pix.n)
            )
            
            # Perform OCR
            result = reader.readtext(img)
            
            # Extract text from OCR results
            page_text = " ".join([detection[1] for detection in result])
            if page_text.strip():
                text_parts.append(page_text)
        
        doc.close()
        
        full_text = " ".join(text_parts)
        
        return {
            "text": full_text,
            "page_count": len(text_parts),
            "parser": "easyocr",
            "success": len(full_text.strip()) > 0,
            "ocr_used": True,
            "time_budget_exhausted": budget_exhausted,
        }
        
    except Exception as e:
        return {
            "text": "",
            "page_count": 0,
            "parser": "easyocr",
            "success": False,
            "ocr_used": True,
            "error": str(e)
        }
