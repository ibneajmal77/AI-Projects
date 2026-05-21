"""Tests for Pydantic extraction schemas."""

import pytest
from pydantic import ValidationError

from app.schemas.extraction.bank_statement import BankStatementSchema
from app.schemas.extraction.invoice import InvoiceSchema


class TestInvoiceSchema:
    def test_valid_invoice(self, sample_invoice_data):
        invoice = InvoiceSchema.model_validate(sample_invoice_data)
        assert invoice.vendor_name.value == "Acme Corp"
        assert invoice.total_amount.value == "1234.56"

    def test_low_confidence_fields_detected(self):
        data = {
            "vendor_name": {"value": "Corp", "confidence": 0.95},
            "invoice_number": {"value": "INV-001", "confidence": 0.99},
            "invoice_date": {"value": "2024-01-01", "confidence": 0.98},
            "total_amount": {"value": "500", "confidence": 0.40},  # low
            "currency": {"value": "USD", "confidence": 0.99},
        }
        invoice = InvoiceSchema.model_validate(data)
        low = invoice.low_confidence_fields(threshold=0.7)
        assert "total_amount" in low

    def test_unknown_currency_lowers_confidence(self):
        data = {
            "vendor_name": {"value": "Corp", "confidence": 0.95},
            "invoice_number": {"value": "INV-001", "confidence": 0.99},
            "invoice_date": {"value": "2024-01-01", "confidence": 0.98},
            "total_amount": {"value": "100", "confidence": 0.99},
            "currency": {"value": "XYZ", "confidence": 0.99},  # unknown currency
        }
        invoice = InvoiceSchema.model_validate(data)
        assert invoice.currency.confidence <= 0.6


class TestBankStatementSchema:
    def test_valid_bank_statement(self):
        data = {
            "bank_name": {"value": "HSBC", "confidence": 0.99},
            "account_holder_name": {"value": "John Doe", "confidence": 0.98},
            "account_number": {"value": "****1234", "confidence": 0.99},
            "currency": {"value": "GBP", "confidence": 0.99},
            "statement_date": {"value": "2024-01-31", "confidence": 0.99},
            "period_from": {"value": "2024-01-01", "confidence": 0.99},
            "period_to": {"value": "2024-01-31", "confidence": 0.99},
            "opening_balance": {"value": "1000.00", "confidence": 0.99},
            "closing_balance": {"value": "1500.00", "confidence": 0.99},
            "total_credits": {"value": "700.00", "confidence": 0.95},
            "total_debits": {"value": "200.00", "confidence": 0.95},
        }
        stmt = BankStatementSchema.model_validate(data)
        # 1000 + 700 - 200 = 1500 — arithmetic passes
        assert stmt.closing_balance.confidence >= 0.5

    def test_balance_mismatch_lowers_confidence(self):
        data = {
            "bank_name": {"value": "HSBC", "confidence": 0.99},
            "account_holder_name": {"value": "Jane", "confidence": 0.99},
            "account_number": {"value": "****5678", "confidence": 0.99},
            "currency": {"value": "USD", "confidence": 0.99},
            "statement_date": {"value": "2024-01-31", "confidence": 0.99},
            "period_from": {"value": "2024-01-01", "confidence": 0.99},
            "period_to": {"value": "2024-01-31", "confidence": 0.99},
            "opening_balance": {"value": "1000.00", "confidence": 0.99},
            "closing_balance": {"value": "9999.00", "confidence": 0.99},  # wrong
            "total_credits": {"value": "700.00", "confidence": 0.95},
            "total_debits": {"value": "200.00", "confidence": 0.95},
        }
        stmt = BankStatementSchema.model_validate(data)
        # 1000 + 700 - 200 = 1500 ≠ 9999 → confidence penalized
        assert stmt.closing_balance.confidence <= 0.5
