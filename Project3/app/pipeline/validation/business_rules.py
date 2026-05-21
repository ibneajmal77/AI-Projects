"""Per-document-type business validation rules applied after Pydantic parsing."""

from decimal import Decimal, InvalidOperation
from typing import Any


class BusinessRuleViolation:
    def __init__(self, rule: str, field: str, message: str):
        self.rule = rule
        self.field = field
        self.message = message

    def __repr__(self) -> str:
        return f"[{self.rule}] {self.field}: {self.message}"


class BusinessRuleValidator:
    def validate(self, document_type: str, data: dict[str, Any]) -> list[BusinessRuleViolation]:
        fn = getattr(self, f"_validate_{document_type}", None)
        if fn is None:
            return []
        return fn(data)

    def _validate_invoice(self, data: dict) -> list[BusinessRuleViolation]:
        violations = []

        total = self._decimal(data.get("total_amount", {}).get("value"))
        subtotal = self._decimal(data.get("subtotal", {}).get("value"))

        # total_amount > 0
        if total is not None and total <= 0:
            violations.append(BusinessRuleViolation(
                "INVOICE_TOTAL_POSITIVE", "total_amount", f"Total must be > 0, got {total}"
            ))

        # subtotal + taxes ≈ total
        if total is not None and subtotal is not None:
            taxes = data.get("taxes", [])
            tax_sum = sum(
                self._decimal(t.get("amount")) or Decimal(0) for t in taxes
            )
            computed = subtotal + tax_sum
            if abs(computed - total) > Decimal("0.10"):
                violations.append(BusinessRuleViolation(
                    "INVOICE_ARITHMETIC",
                    "total_amount",
                    f"subtotal({subtotal}) + taxes({tax_sum}) = {computed} ≠ total({total})",
                ))

        # Invoice date must be present
        if not data.get("invoice_date", {}).get("value"):
            violations.append(BusinessRuleViolation(
                "INVOICE_DATE_REQUIRED", "invoice_date", "Invoice date is required"
            ))

        return violations

    def _validate_bank_statement(self, data: dict) -> list[BusinessRuleViolation]:
        violations = []
        opening = self._decimal(data.get("opening_balance", {}).get("value"))
        closing = self._decimal(data.get("closing_balance", {}).get("value"))
        total_credits = self._decimal(data.get("total_credits", {}).get("value"))
        total_debits = self._decimal(data.get("total_debits", {}).get("value"))

        if all(v is not None for v in [opening, closing, total_credits, total_debits]):
            expected = opening + total_credits - total_debits
            if abs(expected - closing) > Decimal("1.00"):
                violations.append(BusinessRuleViolation(
                    "BALANCE_ARITHMETIC",
                    "closing_balance",
                    f"Opening({opening})+Credits({total_credits})-Debits({total_debits})={expected} ≠ Closing({closing})",
                ))

        return violations

    def _validate_kyc(self, data: dict) -> list[BusinessRuleViolation]:
        violations = []
        is_expired = data.get("is_expired")
        if is_expired:
            violations.append(BusinessRuleViolation(
                "KYC_EXPIRED", "expiry_date", "KYC document is expired"
            ))
        return violations

    def _validate_claim_form(self, data: dict) -> list[BusinessRuleViolation]:
        violations = []
        total = self._decimal(data.get("total_claimed_amount", {}).get("value"))
        if total is not None and total <= 0:
            violations.append(BusinessRuleViolation(
                "CLAIM_AMOUNT_POSITIVE", "total_claimed_amount", f"Claim amount must be > 0"
            ))
        return violations

    def _decimal(self, value: Any) -> Decimal | None:
        if value is None:
            return None
        try:
            return Decimal(str(value).replace(",", "").replace(" ", ""))
        except (InvalidOperation, ValueError):
            return None
