"""Tests for confidence scoring and calibration."""

import pytest

from app.pipeline.confidence.scorer import ConfidenceScorer


class TestConfidenceScorer:
    def setup_method(self):
        self.scorer = ConfidenceScorer()

    def test_high_confidence_all_fields(self, sample_invoice_data):
        result = self.scorer.score(sample_invoice_data, "invoice")
        assert result.overall_confidence > 0.7
        assert result.calibration_factor == 0.95  # invoice calibration

    def test_low_confidence_field_flagged(self):
        data = {
            "vendor_name": {"value": "Acme", "confidence": 0.95},
            "total_amount": {"value": "100", "confidence": 0.30},  # low
            "invoice_number": {"value": "INV-001", "confidence": 0.99},
        }
        result = self.scorer.score(data, "invoice")
        assert "total_amount" in result.low_confidence_fields
        assert result.needs_review is True

    def test_unknown_doc_type_uses_lowest_calibration(self):
        data = {"field1": {"value": "x", "confidence": 0.95}}
        result = self.scorer.score(data, "unknown")
        assert result.calibration_factor == 0.75

    def test_business_rule_violation_lowers_confidence(self):
        from app.pipeline.validation.business_rules import BusinessRuleViolation

        data = {"total_amount": {"value": "100", "confidence": 0.99}}
        violation = BusinessRuleViolation("TOTAL_POSITIVE", "total_amount", "negative total")
        result = self.scorer.score(data, "invoice", business_rule_violations=[violation])
        assert result.per_field_scores.get("total_amount", 1.0) <= 0.50

    def test_weighted_average_weights_critical_fields_more(self):
        # total_amount (weight 2.0) at 0.5 should drag overall below a minor field at 0.9
        data = {
            "total_amount": {"value": "100", "confidence": 0.50},
            "payment_terms": {"value": "net30", "confidence": 0.90},
        }
        result = self.scorer.score(data, "invoice")
        assert result.overall_confidence < 0.70

    def test_empty_extraction_returns_zero(self):
        result = self.scorer.score({}, "invoice")
        assert result.overall_confidence == 0.0
