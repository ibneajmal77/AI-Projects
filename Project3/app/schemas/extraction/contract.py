from pydantic import BaseModel, Field


class FieldWithConfidence(BaseModel):
    value: str | None
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str | None = None


class Party(BaseModel):
    name: FieldWithConfidence
    role: FieldWithConfidence  # buyer, seller, employer, employee, licensor, licensee
    address: FieldWithConfidence | None = None
    registration_number: FieldWithConfidence | None = None
    signatory_name: FieldWithConfidence | None = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class Obligation(BaseModel):
    party: str
    description: str
    deadline: str | None = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class ContractSchema(BaseModel):
    """Structured extraction schema for legal contracts."""

    contract_type: FieldWithConfidence  # NDA, SLA, Employment, License, Purchase, etc.
    contract_number: FieldWithConfidence | None = None
    title: FieldWithConfidence | None = None

    # Parties
    parties: list[Party] = Field(default_factory=list, min_length=1)

    # Dates
    effective_date: FieldWithConfidence
    expiry_date: FieldWithConfidence | None = None
    execution_date: FieldWithConfidence | None = None
    notice_period_days: FieldWithConfidence | None = None

    # Financial
    contract_value: FieldWithConfidence | None = None
    currency: FieldWithConfidence | None = None
    payment_schedule: FieldWithConfidence | None = None

    # Legal
    governing_law: FieldWithConfidence | None = None
    jurisdiction: FieldWithConfidence | None = None
    dispute_resolution: FieldWithConfidence | None = None  # arbitration, litigation, mediation
    confidentiality_clause: bool | None = None
    non_compete_clause: bool | None = None
    liability_cap: FieldWithConfidence | None = None
    termination_clauses: list[str] = Field(default_factory=list)

    # Key obligations
    obligations: list[Obligation] = Field(default_factory=list)

    # SLA (if service contract)
    sla_uptime_percent: FieldWithConfidence | None = None
    sla_response_time: FieldWithConfidence | None = None

    overall_confidence: float | None = None

    def low_confidence_fields(self, threshold: float = 0.7) -> list[str]:
        low = []
        for field_name, value in self.model_dump().items():
            if isinstance(value, dict) and "confidence" in value:
                if value["confidence"] < threshold:
                    low.append(field_name)
        return low
