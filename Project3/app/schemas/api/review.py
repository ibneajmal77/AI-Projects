from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ReviewQueueItem(BaseModel):
    document_id: str
    document_type: str | None
    original_filename: str
    overall_confidence: float | None
    low_confidence_fields: list[str]
    submitted_at: datetime
    review_sla_deadline: datetime

    model_config = {"from_attributes": True}


class ReviewQueueResponse(BaseModel):
    items: list[ReviewQueueItem]
    total: int


class ReviewSubmitRequest(BaseModel):
    corrected_data: dict[str, Any] = Field(
        description="Corrected extraction fields. Only include fields being corrected."
    )
    reviewer_notes: str | None = Field(default=None, max_length=2000)
    approved: bool = Field(description="True to approve; False to reject/escalate")


class ReviewSubmitResponse(BaseModel):
    document_id: str
    status: str
    message: str
