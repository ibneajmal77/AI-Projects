"""Tests for OCR engine routing logic."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.pipeline.ocr.router import OCRRouter


class TestOCRRouter:
    def setup_method(self):
        self.router = OCRRouter(cloud_provider="azure")

    @patch("app.pipeline.ocr.pymupdf_engine.PyMuPDFEngine.has_text_layer", return_value=True)
    async def test_routes_text_pdf_to_pymupdf(self, mock_has_text):
        with patch.object(self.router._pymupdf, "extract", new_callable=AsyncMock) as mock_extract:
            mock_extract.return_value = MagicMock(engine="pymupdf", pages=[], total_pages=1)
            await self.router.extract(b"fake-pdf", "application/pdf")
            mock_extract.assert_called_once()

    @patch("app.pipeline.ocr.pymupdf_engine.PyMuPDFEngine.has_text_layer", return_value=False)
    async def test_routes_scanned_pdf_to_azure_di(self, mock_has_text):
        with patch.object(self.router._azure_di, "extract", new_callable=AsyncMock) as mock_extract:
            mock_extract.return_value = MagicMock(engine="azure_document_intelligence", pages=[])
            await self.router.extract(b"scanned-pdf", "application/pdf")
            mock_extract.assert_called_once()

    @patch("app.pipeline.ocr.pymupdf_engine.PyMuPDFEngine.has_text_layer", return_value=False)
    async def test_routes_image_to_azure_di(self, mock_has_text):
        with patch.object(self.router._azure_di, "extract", new_callable=AsyncMock) as mock_extract:
            mock_extract.return_value = MagicMock(engine="azure_document_intelligence", pages=[])
            await self.router.extract(b"image-bytes", "image/png")
            mock_extract.assert_called_once()

    @patch("app.pipeline.ocr.pymupdf_engine.PyMuPDFEngine.has_text_layer", return_value=False)
    async def test_routes_image_to_textract_for_aws(self, mock_has_text):
        aws_router = OCRRouter(cloud_provider="aws")
        with patch.object(aws_router._textract, "extract", new_callable=AsyncMock) as mock_extract:
            mock_extract.return_value = MagicMock(engine="aws_textract", pages=[])
            await aws_router.extract(b"image-bytes", "image/png")
            mock_extract.assert_called_once()
