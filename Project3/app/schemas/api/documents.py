import uuid
from datetime import datetime
from typing import Any

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator


class DocumentSubmitResponse(BaseModel):
    document_id: str
    status: str
    message: str
    estimated_completion_seconds: int = 30


class DocumentStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    # Accept 'document_id' (API callers) or 'id' (ORM objects returned directly)
    document_id: str = Field(validation_alias=AliasChoices("document_id", "id"))

    @field_validator("document_id", mode="before")
    @classmethod
    def coerce_uuid_to_str(cls, v: Any) -> str:
        return str(v)

    status: str
    document_type: str | None = None
    classification_confidence: float | None = None
    overall_confidence: float | None = None
    review_required: bool = False
    low_confidence_fields: list[str] | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
    total_duration_ms: int | None = None
    llm_cost_usd: float = 0.0


class DocumentResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    document_id: str = Field(validation_alias=AliasChoices("document_id", "id"))

    @field_validator("document_id", mode="before")
    @classmethod
    def coerce_uuid_to_str(cls, v: Any) -> str:
        return str(v)

    document_type: str
    status: str
    extracted_data: dict[str, Any] | None = None
    confidence_scores: dict[str, float] | None = None
    overall_confidence: float | None = None
    low_confidence_fields: list[str] | None = None
    review_required: bool = False
    reviewed_data: dict[str, Any] | None = None
    ocr_engine_used: str | None = None
    page_count: int | None = None
    llm_input_tokens: int = 0
    llm_output_tokens: int = 0
    llm_cost_usd: float = 0.0
    created_at: datetime


class DocumentListResponse(BaseModel):
    items: list[DocumentStatusResponse]
    total: int
    page: int
    page_size: int


class WebhookPayload(BaseModel):
    """Azure Blob / S3 event webhook body."""
    event_type: str
    blob_url: str | None = None
    s3_bucket: str | None = None
    s3_key: str | None = None
    tenant_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
