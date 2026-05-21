"""Tests for document chunking strategy."""

import pytest

from app.pipeline.extraction.chunker import DocumentChunker
from app.pipeline.ocr.base import OCRResult, PageContent


def make_ocr_result(n_pages: int) -> OCRResult:
    pages = [
        PageContent(page_number=i + 1, text=f"Page {i + 1} content.")
        for i in range(n_pages)
    ]
    return OCRResult.from_pages("pymupdf", pages)


class TestDocumentChunker:
    def setup_method(self):
        self.chunker = DocumentChunker(max_pages_per_chunk=15, overlap_pages=1)

    def test_small_doc_is_single_chunk(self):
        ocr = make_ocr_result(10)
        chunks = self.chunker.chunk(ocr)
        assert len(chunks) == 1
        assert chunks[0].is_first
        assert chunks[0].is_last
        assert chunks[0].chunk_index == 0

    def test_large_doc_splits_correctly(self):
        ocr = make_ocr_result(40)
        chunks = self.chunker.chunk(ocr)
        assert len(chunks) > 1
        assert chunks[0].is_first
        assert chunks[-1].is_last

    def test_overlap_included(self):
        ocr = make_ocr_result(20)  # 20 pages, max 15, overlap 1
        chunks = self.chunker.chunk(ocr)
        # first chunk: pages 1-15, second: pages 15-20 (overlap page 15)
        assert 15 in chunks[0].page_numbers
        assert 15 in chunks[1].page_numbers  # overlap

    def test_empty_ocr_returns_empty(self):
        ocr = OCRResult.from_pages("pymupdf", [])
        chunks = self.chunker.chunk(ocr)
        assert chunks == []

    def test_exactly_max_pages_is_single_chunk(self):
        ocr = make_ocr_result(15)
        chunks = self.chunker.chunk(ocr)
        assert len(chunks) == 1

    def test_chunk_text_matches_pages(self):
        ocr = make_ocr_result(5)
        chunks = self.chunker.chunk(ocr)
        for chunk in chunks:
            for page in chunk.pages:
                assert page.text in chunk.text
