"""OCR engine selection — routes each document to the optimal engine.

Routing logic:
  DOCX / XLSX / HTML / EML → native parsers (free, no API call)
  PDF with text layer      → pymupdf (free, fast)
  PDF scanned / image      → Azure DI (azure) or Textract (aws)
  PNG / JPEG / TIFF        → Azure DI or Textract
"""

import logging

from app.pipeline.ocr.azure_di_engine import AzureDocumentIntelligenceEngine
from app.pipeline.ocr.base import BaseOCREngine, OCRResult
from app.pipeline.ocr.docx_engine import DocxEngine, EmlEngine, HtmlEngine, XlsxEngine
from app.pipeline.ocr.pymupdf_engine import PyMuPDFEngine
from app.pipeline.ocr.textract_engine import AWSTextractEngine

logger = logging.getLogger(__name__)


class OCRRouter:
    def __init__(self, cloud_provider: str = "azure"):
        self._pymupdf = PyMuPDFEngine()
        self._azure_di = AzureDocumentIntelligenceEngine()
        self._textract = AWSTextractEngine()
        self._docx = DocxEngine()
        self._xlsx = XlsxEngine()
        self._html = HtmlEngine()
        self._eml = EmlEngine()
        self._cloud_provider = cloud_provider

    async def extract(self, file_bytes: bytes, mime_type: str) -> OCRResult:
        engine = self._select_engine(file_bytes, mime_type)
        logger.info("OCR routing: mime=%s → engine=%s", mime_type, engine.engine_name)
        return await engine.extract(file_bytes, mime_type)

    def _select_engine(self, file_bytes: bytes, mime_type: str) -> BaseOCREngine:
        # Native-format handlers — no OCR needed
        if mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            return self._docx
        if mime_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":
            return self._xlsx
        if mime_type == "text/html":
            return self._html
        if mime_type == "message/rfc822":
            return self._eml

        # PDF: text-native → pymupdf (fast, free); scanned → cloud OCR
        if mime_type == "application/pdf":
            if PyMuPDFEngine.has_text_layer(file_bytes):
                return self._pymupdf
            return self._azure_di if self._cloud_provider == "azure" else self._textract

        # Images always go to cloud OCR
        if mime_type in {"image/png", "image/jpeg", "image/tiff"}:
            return self._azure_di if self._cloud_provider == "azure" else self._textract

        # Unknown fallback
        logger.warning("No dedicated engine for MIME type %s — falling back to pymupdf", mime_type)
        return self._pymupdf
