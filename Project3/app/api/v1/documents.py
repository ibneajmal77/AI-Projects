"""Document submission, status polling, and result retrieval endpoints."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditLogger
from app.core.exceptions import (
    DuplicateDocumentError,
    http_404,
    http_409,
    http_422,
)
from app.db.repositories.document_repo import DocumentRepository
from app.db.session import get_db
from app.dependencies import CurrentUser, get_current_user
from app.models.document import Document, DocumentStatus
from app.pipeline.ingestion.deduplicator import DocumentDeduplicator
from app.pipeline.ingestion.storage import get_storage_client
from app.pipeline.ingestion.validator import IngestionValidator
from app.schemas.api.documents import (
    DocumentListResponse,
    DocumentResultResponse,
    DocumentStatusResponse,
    DocumentSubmitResponse,
)
from app.utils.hashing import sha256_bytes
from app.workers.tasks import process_document

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/submit", response_model=DocumentSubmitResponse, status_code=202)
async def submit_document(
    file: UploadFile = File(...),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    file_bytes = await file.read()
    validator = IngestionValidator()

    try:
        mime_type = validator.validate(file_bytes, file.filename or "unknown")
    except Exception as e:
        raise http_422(str(e))

    content_hash = sha256_bytes(file_bytes)
    repo = DocumentRepository(db)

    existing = await repo.get_by_hash(content_hash, current_user.tenant_id)
    if existing:
        raise http_409(f"Document already processed. ID: {existing.id}")

    storage = get_storage_client()
    storage_path = f"{current_user.tenant_id}/{uuid.uuid4()}/{file.filename}"
    await storage.upload(storage_path, file_bytes, mime_type)

    document = await repo.create(
        tenant_id=current_user.tenant_id,
        submitted_by=current_user.user_id,
        original_filename=file.filename or "unknown",
        mime_type=mime_type,
        file_size_bytes=len(file_bytes),
        content_hash=content_hash,
        storage_path=storage_path,
        status=DocumentStatus.QUEUED,
    )

    task = process_document.apply_async(
        args=[str(document.id)],
        queue="default",
    )
    document.celery_task_id = task.id
    await db.flush()

    audit = AuditLogger(db)
    await audit.log(
        AuditAction.DOC_SUBMITTED,
        resource_type="document",
        resource_id=str(document.id),
        tenant_id=current_user.tenant_id,
        actor_id=current_user.user_id,
        document_id=document.id,
        event_metadata={
            "filename": file.filename,
            "mime_type": mime_type,
            "size_bytes": len(file_bytes),
        },
    )

    from app.monitoring.metrics import docs_submitted_total, queue_depth
    docs_submitted_total.labels(
        tenant_id=str(current_user.tenant_id), document_type="pending"
    ).inc()
    queue_depth.inc()

    return DocumentSubmitResponse(
        document_id=str(document.id),
        status=DocumentStatus.QUEUED,
        message="Document queued for processing",
        estimated_completion_seconds=30,
    )


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
async def get_status(
    document_id: uuid.UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = DocumentRepository(db)
    doc = await repo.get(document_id, current_user.tenant_id)
    if not doc:
        raise http_404("Document")
    return doc


@router.get("/{document_id}/result", response_model=DocumentResultResponse)
async def get_result(
    document_id: uuid.UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = DocumentRepository(db)
    doc = await repo.get(document_id, current_user.tenant_id)
    if not doc:
        raise http_404("Document")
    if doc.status not in [
        DocumentStatus.COMPLETED, DocumentStatus.REVIEW_REQUIRED
    ]:
        raise http_422(f"Document not ready. Current status: {doc.status}")

    audit = AuditLogger(db)
    await audit.log(
        AuditAction.DOC_DOWNLOADED,
        resource_type="document",
        resource_id=str(doc.id),
        tenant_id=current_user.tenant_id,
        actor_id=current_user.user_id,
        document_id=doc.id,
    )
    return doc


@router.get("/", response_model=DocumentListResponse)
async def list_documents(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: str | None = Query(default=None),
    document_type: str | None = Query(default=None),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = DocumentRepository(db)
    docs, total = await repo.list_for_tenant(
        current_user.tenant_id, page=page, page_size=page_size,
        status=status, document_type=document_type,
    )
    return DocumentListResponse(
        items=docs, total=total, page=page, page_size=page_size
    )
