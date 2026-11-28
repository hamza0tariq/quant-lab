"""
intake.parsers.pdf_extractor
Extracts clean, structured text and markdown from research PDFs.
Integrates markitdown or pypdf/pdfplumber fallback.
"""

import os
import sys
import logging
from pathlib import Path
from typing import Optional, Dict, Any

logger = logging.getLogger("PDFExtractor")


class PDFExtractor:
    def __init__(self):
        pass

    @staticmethod
    def extract_text_from_pdf(pdf_path: str) -> Dict[str, Any]:
        """
        Extracts clean text and metadata from a PDF file.
        """
        p = Path(pdf_path)
        if not p.exists():
            return {"success": False, "text": "", "error": f"File not found: {pdf_path}"}

        # Method 1: Try markitdown if available
        try:
            from markitdown import MarkItDown
            md = MarkItDown()
            res = md.convert(str(p))
            logger.info(f"Successfully converted PDF via MarkItDown: {p.name}")
            return {
                "success": True,
                "title": p.stem,
                "text": res.text_content,
                "pages": getattr(res, "page_count", 0),
                "extractor": "markitdown"
            }
        except Exception:
            pass

        # Method 2: Fallback to pdfplumber or pypdf
        try:
            import pdfplumber
            full_text = []
            with pdfplumber.open(str(p)) as pdf:
                for idx, page in enumerate(pdf.pages):
                    page_text = page.extract_text()
                    if page_text:
                        full_text.append(f"--- Page {idx+1} ---\n{page_text}")
            logger.info(f"Successfully extracted PDF via pdfplumber: {p.name}")
            return {
                "success": True,
                "title": p.stem,
                "text": "\n\n".join(full_text),
                "pages": len(full_text),
                "extractor": "pdfplumber"
            }
        except Exception as e:
            return {"success": False, "text": "", "error": f"PDF extraction failed: {e}"}
