from pydantic import BaseModel, Field


class FieldWithConfidence(BaseModel):
    value: str | None
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str | None = None


class DamageItem(BaseModel):
    description: str
    estimated_cost: str | None = None
    category: str | None = None  # property, medical, liability, etc.
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class InsuranceClaimSchema(BaseModel):
    """Structured extraction schema for insurance claim forms."""

    # Claim identity
    claim_number: FieldWithConfidence | None = None
    policy_number: FieldWithConfidence
    claim_type: FieldWithConfidence  # auto, property, health, liability, travel

    # Policyholder
    policyholder_name: FieldWithConfidence
    policyholder_dob: FieldWithConfidence | None = None
    policyholder_address: FieldWithConfidence | None = None
    policyholder_contact: FieldWithConfidence | None = None

    # Incident
    incident_date: FieldWithConfidence
    incident_location: FieldWithConfidence | None = None
    incident_description: FieldWithConfidence
    police_report_number: FieldWithConfidence | None = None
    witnesses: list[str] = Field(default_factory=list)

    # Claimant (if different from policyholder)
    claimant_name: FieldWithConfidence | None = None
    claimant_relationship: FieldWithConfidence | None = None

    # Claim amounts
    total_claimed_amount: FieldWithConfidence
    currency: FieldWithConfidence
    damage_items: list[DamageItem] = Field(default_factory=list)

    # Supporting documents listed
    supporting_documents: list[str] = Field(default_factory=list)

    # Status
    claim_status: FieldWithConfidence | None = None  # submitted, under_review, approved, denied

    # Signature
    signed_by: FieldWithConfidence | None = None
    signature_date: FieldWithConfidence | None = None

    overall_confidence: float | None = None

    def low_confidence_fields(self, threshold: float = 0.7) -> list[str]:
        low = []
        for field_name, value in self.model_dump().items():
            if isinstance(value, dict) and "confidence" in value:
                if value["confidence"] < threshold:
                    low.append(field_name)
        return low
