from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator, model_validator


class LineItem(BaseModel):
    description: str
    quantity: float | None = None
    unit_price: Decimal | None = None
    total: Decimal
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class TaxEntry(BaseModel):
    tax_type: str  # VAT, GST, HST, etc.
    rate_percent: float | None = None
    amount: Decimal
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class FieldWithConfidence(BaseModel):
    value: str | None
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str | None = None


class InvoiceSchema(BaseModel):
    """Structured extraction schema for invoices."""

    # Vendor
    vendor_name: FieldWithConfidence
    vendor_address: FieldWithConfidence | None = None
    vendor_tax_id: FieldWithConfidence | None = None
    vendor_email: FieldWithConfidence | None = None

    # Buyer
    buyer_name: FieldWithConfidence | None = None
    buyer_address: FieldWithConfidence | None = None

    # Document IDs
    invoice_number: FieldWithConfidence
    purchase_order_number: FieldWithConfidence | None = None

    # Dates
    invoice_date: FieldWithConfidence
    due_date: FieldWithConfidence | None = None
    service_period_start: FieldWithConfidence | None = None
    service_period_end: FieldWithConfidence | None = None

    # Amounts
    subtotal: FieldWithConfidence | None = None
    discount_amount: FieldWithConfidence | None = None
    taxes: list[TaxEntry] = Field(default_factory=list)
    total_amount: FieldWithConfidence
    currency: FieldWithConfidence

    # Line items
    line_items: list[LineItem] = Field(default_factory=list)

    # Payment
    payment_terms: FieldWithConfidence | None = None
    bank_account: FieldWithConfidence | None = None
    iban: FieldWithConfidence | None = None

    # Overall document confidence (populated by confidence scorer)
    overall_confidence: float | None = None

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, v: FieldWithConfidence) -> FieldWithConfidence:
        valid_currencies = {"USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "PKR", "INR"}
        if v.value and v.value.upper() not in valid_currencies:
            # Don't reject — just flag lower confidence
            v.confidence = min(v.confidence, 0.6)
        return v

    def low_confidence_fields(self, threshold: float = 0.7) -> list[str]:
        """Return list of field names below confidence threshold."""
        low = []
        for field_name, value in self.model_dump().items():
            if isinstance(value, dict) and "confidence" in value:
                if value["confidence"] < threshold:
                    low.append(field_name)
        return low
