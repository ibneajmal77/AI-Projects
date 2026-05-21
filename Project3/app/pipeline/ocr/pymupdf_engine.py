import time
from io import BytesIO

import fitz  # pymupdf
import pdfplumber

from app.pipeline.ocr.base import BaseOCREngine, OCRResult, PageContent


class PyMuPDFEngine(BaseOCREngine):
    """Fast, free OCR for text-native PDFs. No API calls."""

    @property
    def engine_name(self) -> str:
        return "pymupdf"

    @property
    def supported_mime_types(self) -> set[str]:
        return {"application/pdf"}

    async def extract(self, file_bytes: bytes, mime_type: str) -> OCRResult:
        start = time.monotonic()
        pages: list[PageContent] = []

        # Use pdfplumber for table-aware extraction
        with pdfplumber.open(BytesIO(file_bytes)) as pdf:
            for i, page in enumerate(pdf.pages):
                text = page.extract_text() or ""
                raw_tables = page.extract_tables() or []
                tables = [
                    {"rows": [[cell or "" for cell in row] for row in t]}
                    for t in raw_tables
                    if t
                ]
                pages.append(PageContent(
                    page_number=i + 1,
                    text=text,
                    tables=tables,
                    confidence=1.0,  # Native text — high confidence
                ))

        duration_ms = int((time.monotonic() - start) * 1000)
        return OCRResult.from_pages(self.engine_name, pages, duration_ms)

    @staticmethod
    def has_text_layer(file_bytes: bytes) -> bool:
        """Return True if the PDF has a native text layer (not scanned)."""
        try:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            for page in doc:
                if page.get_text().strip():
                    return True
            return False
        except Exception:
            return False
