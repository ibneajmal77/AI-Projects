"""Tests for business rule validation."""

import pytest

from app.pipeline.validation.business_rules import BusinessRuleValidator


class TestBusinessRules:
    def setup_method(self):
        self.validator = BusinessRuleValidator()

    def test_invoice_valid(self):
        data = {
            "total_amount": {"value": "1232.00"},
            "subtotal": {"value": "1100.00"},
            "taxes": [{"tax_type": "VAT", "amount": 132.00}],
            "invoice_date": {"value": "2024-01-15"},
        }
        violations = self.validator.validate("invoice", data)
        assert len(violations) == 0

    def test_invoice_negative_total(self):
        data = {
            "total_amount": {"value": "-100"},
            "invoice_date": {"value": "2024-01-15"},
        }
        violations = self.validator.validate("invoice", data)
        assert any(v.rule == "INVOICE_TOTAL_POSITIVE" for v in violations)

    def test_invoice_arithmetic_mismatch(self):
        data = {
            "total_amount": {"value": "1000.00"},
            "subtotal": {"value": "500.00"},
            "taxes": [{"tax_type": "VAT", "amount": 50.00}],
            "invoice_date": {"value": "2024-01-01"},
        }
        violations = self.validator.validate("invoice", data)
        assert any(v.rule == "INVOICE_ARITHMETIC" for v in violations)

    def test_kyc_expired_flagged(self):
        data = {"is_expired": True}
        violations = self.validator.validate("kyc", data)
        assert any(v.rule == "KYC_EXPIRED" for v in violations)

    def test_claim_negative_amount(self):
        data = {
            "total_claimed_amount": {"value": "0"},
            "currency": {"value": "USD"},
        }
        violations = self.validator.validate("claim_form", data)
        assert any(v.rule == "CLAIM_AMOUNT_POSITIVE" for v in violations)

    def test_unknown_doc_type_no_violations(self):
        violations = self.validator.validate("some_unknown_type", {})
        assert violations == []
