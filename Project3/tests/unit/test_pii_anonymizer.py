"""Tests for PII detection and masking."""

from unittest.mock import MagicMock, patch

import pytest

from app.pipeline.pii.anonymizer import PIIAnonymizer


class TestPIIAnonymizer:
    def test_disabled_returns_original(self, monkeypatch):
        monkeypatch.setattr("app.pipeline.pii.anonymizer.settings.PRESIDIO_ENABLED", False)
        anonymizer = PIIAnonymizer()
        result = anonymizer.analyze_and_mask("My name is John Smith, email: john@example.com")
        assert result.masked_text == "My name is John Smith, email: john@example.com"
        assert result.entities_found == []

    def test_no_pii_passthrough(self):
        anonymizer = PIIAnonymizer()
        # Mock Presidio to return no entities
        anonymizer._ready = True
        mock_analyzer = MagicMock()
        mock_analyzer.analyze.return_value = []
        anonymizer._analyzer = mock_analyzer

        result = anonymizer.analyze_and_mask("Invoice total is $1,234.56")
        assert result.masked_text == "Invoice total is $1,234.56"
        assert result.entities_found == []

    def test_is_pii_heavy_true_when_many_entities(self, monkeypatch):
        monkeypatch.setattr("app.pipeline.pii.anonymizer.settings.PRESIDIO_ENABLED", True)
        anonymizer = PIIAnonymizer()
        anonymizer._ready = True

        # Mock 5 PII entities found
        mock_results = [MagicMock(entity_type="PERSON", start=0, end=5, score=0.9) for _ in range(5)]
        mock_anonymized = MagicMock()
        mock_anonymized.text = "<PERSON> lives at <LOCATION>. Phone: <PHONE_NUMBER>"

        mock_analyzer = MagicMock()
        mock_analyzer.analyze.return_value = mock_results
        mock_anonymizer = MagicMock()
        mock_anonymizer.anonymize.return_value = mock_anonymized

        anonymizer._analyzer = mock_analyzer
        anonymizer._anonymizer = mock_anonymizer

        assert anonymizer.is_pii_heavy("text with many pii fields") is True
