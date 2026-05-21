"""Human review queue endpoints."""

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.audit import AuditAction, AuditLogger
from app.core.exceptions import http_404, http_422
from app.db.repositories.document_repo import DocumentRepository
from app.db.session import get_db
from app.dependencies import CurrentUser, RequireReviewer
from app.models.document import DocumentStatus
from app.schemas.api.review import (
    ReviewQueueItem,
    ReviewQueueResponse,
    ReviewSubmitRequest,
    ReviewSubmitResponse,
)

router = APIRouter(prefix="/review", tags=["Human Review"])


@router.get("/queue", response_model=ReviewQueueResponse)
async def get_review_queue(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: CurrentUser = Depends(RequireReviewer),
    db: AsyncSession = Depends(get_db),
):
    repo = DocumentRepository(db)
    docs, total = await repo.get_review_queue(
        current_user.tenant_id, page=page, page_size=page_size
    )

    items = [
        ReviewQueueItem(
            document_id=str(d.id),
            document_type=d.document_type,
            original_filename=d.original_filename,
            overall_confidence=d.overall_confidence,
            low_confidence_fields=d.low_confidence_fields or [],
            submitted_at=d.created_at,
            review_sla_deadline=d.created_at + timedelta(hours=settings.REVIEW_SLA_HOURS),
        )
        for d in docs
    ]
    return ReviewQueueResponse(items=items, total=total)


@router.post("/{document_id}", response_model=ReviewSubmitResponse)
async def submit_review(
    document_id: uuid.UUID,
    payload: ReviewSubmitRequest,
    current_user: CurrentUser = Depends(RequireReviewer),
    db: AsyncSession = Depends(get_db),
):
    repo = DocumentRepository(db)
    doc = await repo.get(document_id, current_user.tenant_id)

    if not doc:
        raise http_404("Document")
    if doc.status not in [DocumentStatus.REVIEW_REQUIRED]:
        raise http_422(f"Document is not in review state. Current: {doc.status}")

    doc.reviewed_by = current_user.user_id
    doc.reviewed_data = payload.corrected_data
    doc.status = DocumentStatus.COMPLETED if payload.approved else DocumentStatus.FAILED
    doc.review_required = False
    await db.flush()

    audit = AuditLogger(db)
    await audit.log(
        AuditAction.DOC_REVIEWED,
        resource_type="document",
        resource_id=str(doc.id),
        tenant_id=current_user.tenant_id,
        actor_id=current_user.user_id,
        document_id=doc.id,
        status_before=DocumentStatus.REVIEW_REQUIRED,
        status_after=doc.status,
        event_metadata={
            "approved": payload.approved,
            "corrected_fields": list(payload.corrected_data.keys()),
            "reviewer_notes": payload.reviewer_notes,
        },
    )

    return ReviewSubmitResponse(
        document_id=str(doc.id),
        status=doc.status,
        message="Review submitted. Corrections saved for fine-tuning dataset.",
    )
