from pydantic import BaseModel, Field


class FieldWithConfidence(BaseModel):
    value: str | None
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str | None = None


class KYCDocumentSchema(BaseModel):
    """Know-Your-Customer document extraction — passports, IDs, utility bills."""

    document_type: FieldWithConfidence  # passport, national_id, driver_license, utility_bill, bank_statement
    issuing_country: FieldWithConfidence | None = None
    issuing_authority: FieldWithConfidence | None = None

    # Personal details (PII — masked in GDPR scope, returned as masked placeholders)
    full_name: FieldWithConfidence
    date_of_birth: FieldWithConfidence | None = None
    nationality: FieldWithConfidence | None = None
    gender: FieldWithConfidence | None = None

    # Document identifiers
    document_number: FieldWithConfidence
    issue_date: FieldWithConfidence | None = None
    expiry_date: FieldWithConfidence | None = None
    is_expired: bool | None = None

    # Address (for utility bills / proof of address)
    address_line1: FieldWithConfidence | None = None
    address_line2: FieldWithConfidence | None = None
    city: FieldWithConfidence | None = None
    postal_code: FieldWithConfidence | None = None
    country: FieldWithConfidence | None = None

    # MRZ (Machine Readable Zone) — passports
    mrz_line1: FieldWithConfidence | None = None
    mrz_line2: FieldWithConfidence | None = None

    # Document quality
    image_quality_score: float | None = None     # 0.0 - 1.0
    is_tampered: bool | None = None
    face_detected: bool | None = None

    overall_confidence: float | None = None

    def low_confidence_fields(self, threshold: float = 0.7) -> list[str]:
        low = []
        for field_name, value in self.model_dump().items():
            if isinstance(value, dict) and "confidence" in value:
                if value["confidence"] < threshold:
                    low.append(field_name)
        return low
