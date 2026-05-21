from decimal import Decimal

from pydantic import BaseModel, Field, model_validator


class FieldWithConfidence(BaseModel):
    value: str | None
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str | None = None


class Transaction(BaseModel):
    date: str
    description: str
    reference: str | None = None
    debit: Decimal | None = None
    credit: Decimal | None = None
    balance: Decimal | None = None
    category: str | None = None   # salary, rent, utilities, transfer, etc.
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class BankStatementSchema(BaseModel):
    """Structured extraction for bank statements."""

    # Bank and account
    bank_name: FieldWithConfidence
    bank_branch: FieldWithConfidence | None = None
    account_holder_name: FieldWithConfidence
    account_number: FieldWithConfidence   # masked after PII detection
    account_type: FieldWithConfidence | None = None  # checking, savings, current
    iban: FieldWithConfidence | None = None
    swift_bic: FieldWithConfidence | None = None
    currency: FieldWithConfidence

    # Statement period
    statement_date: FieldWithConfidence
    period_from: FieldWithConfidence
    period_to: FieldWithConfidence

    # Balances
    opening_balance: FieldWithConfidence
    closing_balance: FieldWithConfidence
    total_credits: FieldWithConfidence | None = None
    total_debits: FieldWithConfidence | None = None

    # Transactions
    transactions: list[Transaction] = Field(default_factory=list)
    transaction_count: int | None = None

    overall_confidence: float | None = None

    @model_validator(mode="after")
    def validate_balance_arithmetic(self) -> "BankStatementSchema":
        """Cross-field: opening + credits - debits should ≈ closing."""
        try:
            if all([
                self.opening_balance.value,
                self.closing_balance.value,
                self.total_credits and self.total_credits.value,
                self.total_debits and self.total_debits.value,
            ]):
                opening = Decimal(self.opening_balance.value.replace(",", ""))
                credits = Decimal(self.total_credits.value.replace(",", ""))
                debits = Decimal(self.total_debits.value.replace(",", ""))
                closing = Decimal(self.closing_balance.value.replace(",", ""))
                expected = opening + credits - debits
                if abs(expected - closing) > Decimal("0.02"):  # tolerate rounding
                    self.closing_balance.confidence = min(self.closing_balance.confidence, 0.5)
        except Exception:
            pass
        return self

    def low_confidence_fields(self, threshold: float = 0.7) -> list[str]:
        low = []
        for field_name, value in self.model_dump().items():
            if isinstance(value, dict) and "confidence" in value:
                if value["confidence"] < threshold:
                    low.append(field_name)
        return low
