"""Integration tests for the document processing pipeline."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.pipeline.extraction.chunker import DocumentChunker
from app.pipeline.extraction.merger import ChunkMerger
from app.pipeline.ocr.base import OCRResult, PageContent
from app.pipeline.validation.business_rules import BusinessRuleValidator
from app.pipeline.validation.ge_validator import StatisticalValidator


class TestPipelineMerger:
    def setup_method(self):
        self.merger = ChunkMerger()

    def test_single_chunk_returns_unchanged(self):
        data = [{"vendor_name": {"value": "Acme", "confidence": 0.9}}]
        result = self.merger.merge(data, "invoice")
        assert result == data[0]

    def test_multi_chunk_picks_highest_confidence(self):
        chunks = [
            {"vendor_name": {"value": "Acme Corp", "confidence": 0.95}},
            {"vendor_name": {"value": "Acme", "confidence": 0.60}},
        ]
        result = self.merger.merge(chunks, "invoice")
        assert result["vendor_name"]["value"] == "Acme Corp"

    def test_list_fields_concatenated(self):
        chunks = [
            {"line_items": [{"description": "Item A", "total": 100.0}]},
            {"line_items": [{"description": "Item B", "total": 200.0}]},
        ]
        result = self.merger.merge(chunks, "invoice")
        assert len(result["line_items"]) == 2

    def test_empty_chunks_returns_empty(self):
        result = self.merger.merge([], "invoice")
        assert result == {}


class TestStatisticalValidator:
    def setup_method(self):
        self.validator = StatisticalValidator()

    def test_valid_amounts_pass(self):
        data = {"total_amount": {"value": "1234.56"}}
        result = self.validator.validate("invoice", data)
        assert result.checks_failed == 0

    def test_negative_amount_fails(self):
        data = {"total_amount": {"value": "-100"}}
        result = self.validator.validate("invoice", data)
        assert result.checks_failed > 0
        assert any(f["check"] == "amount_non_negative" for f in result.failures)

    def test_valid_date_passes(self):
        data = {"invoice_date": {"value": "2024-01-15"}}
        result = self.validator.validate("invoice", data)
        assert result.checks_failed == 0

    def test_invalid_date_fails(self):
        data = {"invoice_date": {"value": "not-a-date"}}
        result = self.validator.validate("invoice", data)
        assert result.checks_failed > 0

    def test_out_of_range_date_fails(self):
        data = {"invoice_date": {"value": "1800-01-01"}}
        result = self.validator.validate("invoice", data)
        assert result.checks_failed > 0

    def test_success_rate_all_pass(self):
        data = {
            "total_amount": {"value": "500.00"},
            "invoice_date": {"value": "2024-06-15"},
        }
        result = self.validator.validate("invoice", data)
        assert result.success_rate == 1.0


class TestCostTracker:
    def test_cost_calculation(self):
        from app.monitoring.cost_tracker import CostTracker
        tracker = CostTracker(model="gpt-4o")
        cost = tracker.compute_cost(1_000_000, 1_000_000)
        assert cost == pytest.approx(2.50 + 10.00)

    def test_record_accumulates(self):
        from app.monitoring.cost_tracker import CostTracker
        tracker = CostTracker(model="gpt-4o")
        tracker.record("doc-1", "classify", 1000, 100)
        tracker.record("doc-1", "extract", 5000, 500)
        assert tracker.doc_total_usd("doc-1") > 0
        assert tracker.session_total_usd() == tracker.doc_total_usd("doc-1")
