from pydantic import BaseModel, Field


class FieldWithConfidence(BaseModel):
    value: str | None
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str | None = None


class Diagnosis(BaseModel):
    code: str | None = None       # ICD-10 code
    description: str
    type: str | None = None       # primary, secondary, comorbidity
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class Medication(BaseModel):
    name: str
    dosage: str | None = None
    frequency: str | None = None
    route: str | None = None      # oral, IV, topical
    start_date: str | None = None
    end_date: str | None = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class LabResult(BaseModel):
    test_name: str
    value: str
    unit: str | None = None
    reference_range: str | None = None
    flag: str | None = None       # H (high), L (low), C (critical)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class MedicalNoteSchema(BaseModel):
    """Structured extraction schema for clinical notes / discharge summaries."""

    # Document metadata
    note_type: FieldWithConfidence  # discharge_summary, clinical_note, lab_report, prescription, referral
    facility_name: FieldWithConfidence | None = None
    department: FieldWithConfidence | None = None

    # Patient (PII — will be masked before LLM in GDPR/HIPAA scope)
    patient_id: FieldWithConfidence | None = None  # MRN — not full name after masking
    patient_age: FieldWithConfidence | None = None
    patient_gender: FieldWithConfidence | None = None

    # Encounter
    admission_date: FieldWithConfidence | None = None
    discharge_date: FieldWithConfidence | None = None
    visit_date: FieldWithConfidence | None = None
    attending_physician: FieldWithConfidence | None = None
    referring_physician: FieldWithConfidence | None = None

    # Clinical
    chief_complaint: FieldWithConfidence | None = None
    diagnoses: list[Diagnosis] = Field(default_factory=list)
    procedures: list[str] = Field(default_factory=list)
    medications: list[Medication] = Field(default_factory=list)
    lab_results: list[LabResult] = Field(default_factory=list)
    vitals: dict[str, str] = Field(default_factory=dict)  # bp, hr, temp, etc.
    allergies: list[str] = Field(default_factory=list)
    clinical_notes: FieldWithConfidence | None = None  # free-text summary
    discharge_instructions: FieldWithConfidence | None = None
    follow_up_required: FieldWithConfidence | None = None

    overall_confidence: float | None = None

    def low_confidence_fields(self, threshold: float = 0.7) -> list[str]:
        low = []
        for field_name, value in self.model_dump().items():
            if isinstance(value, dict) and "confidence" in value:
                if value["confidence"] < threshold:
                    low.append(field_name)
        return low
