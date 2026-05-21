"""Azure Blob / S3 event webhooks with HMAC-SHA256 signature verification.

Both Azure Event Grid and AWS SNS/SQS sign their payloads. We verify the
signature before trusting any payload content, including the tenant_id.
"""

import hashlib
import hmac
import logging
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.repositories.document_repo import DocumentRepository
from app.db.session import get_db
from app.models.document import DocumentStatus
from app.pipeline.ingestion.storage import get_storage_client
from app.pipeline.ingestion.validator import IngestionValidator
from app.schemas.api.documents import WebhookPayload
from app.utils.hashing import sha256_bytes
from app.workers.tasks import process_document

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


def _verify_hmac(payload_bytes: bytes, signature_header: str, secret: str) -> bool:
    """Return True if the HMAC-SHA256 signature is valid.

    Supports both raw hex and 'sha256=<hex>' prefixed formats.
    """
    if not secret:
        # No secret configured — skip verification (dev only)
        logger.warning("Webhook secret not configured — skipping signature verification")
        return True

    expected = hmac.new(
        secret.encode(), payload_bytes, hashlib.sha256
    ).hexdigest()

    # Strip 'sha256=' prefix if present (GitHub / Azure style)
    received = signature_header.removeprefix("sha256=").strip()

    return hmac.compare_digest(expected, received)


@router.post("/azure-blob", status_code=202)
async def azure_blob_webhook(
    request: Request,
    x_hub_signature_256: str = Header(default=""),
    db: AsyncSession = Depends(get_db),
):
    """Triggered by Azure Event Grid when a new blob is uploaded."""
    raw_body = await request.body()

    if not _verify_hmac(raw_body, x_hub_signature_256, settings.AZURE_WEBHOOK_SECRET):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature",
        )

    payload = WebhookPayload.model_validate_json(raw_body)

    if payload.event_type == "Microsoft.EventGrid.SubscriptionValidationEvent":
        return {"validationResponse": payload.metadata.get("validationCode", "")}

    if not payload.blob_url:
        raise HTTPException(status_code=400, detail="blob_url required")

    tenant_id_str = payload.tenant_id or payload.metadata.get("tenant_id")
    if not tenant_id_str:
        raise HTTPException(status_code=400, detail="tenant_id required in metadata")

    logger.info("Azure blob webhook: %s tenant=%s", payload.blob_url, tenant_id_str)
    return await _enqueue_from_storage(
        storage_path=payload.blob_url,
        tenant_id_str=tenant_id_str,
        metadata=payload.metadata,
        db=db,
    )


@router.post("/s3", status_code=202)
async def s3_webhook(
    request: Request,
    x_hub_signature_256: str = Header(default=""),
    db: AsyncSession = Depends(get_db),
):
    """Triggered by S3 event notification (via SNS/SQS)."""
    raw_body = await request.body()

    if not _verify_hmac(raw_body, x_hub_signature_256, settings.AWS_WEBHOOK_SECRET):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature",
        )

    payload = WebhookPayload.model_validate_json(raw_body)

    if not payload.s3_bucket or not payload.s3_key:
        raise HTTPException(status_code=400, detail="s3_bucket and s3_key required")

    tenant_id_str = payload.tenant_id or payload.metadata.get("tenant_id")
    if not tenant_id_str:
        raise HTTPException(status_code=400, detail="tenant_id required in metadata")

    return await _enqueue_from_storage(
        storage_path=payload.s3_key,
        tenant_id_str=tenant_id_str,
        metadata=payload.metadata,
        db=db,
    )


async def _enqueue_from_storage(
    storage_path: str,
    tenant_id_str: str,
    metadata: dict,
    db: AsyncSession,
) -> dict:
    try:
        tenant_id = uuid.UUID(tenant_id_str)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid tenant_id format")

    storage = get_storage_client()
    try:
        file_bytes = await storage.download(storage_path)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not download file: {e}")

    filename = storage_path.split("/")[-1]
    validator = IngestionValidator()
    try:
        mime_type = validator.validate(file_bytes, filename)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

    content_hash = sha256_bytes(file_bytes)
    repo = DocumentRepository(db)
    existing = await repo.get_by_hash(content_hash, tenant_id)
    if existing:
        return {"status": "duplicate", "document_id": str(existing.id)}

    document = await repo.create(
        tenant_id=tenant_id,
        original_filename=filename,
        mime_type=mime_type,
        file_size_bytes=len(file_bytes),
        content_hash=content_hash,
        storage_path=storage_path,
        status=DocumentStatus.QUEUED,
    )

    task = process_document.apply_async(args=[str(document.id)], queue="default")
    document.celery_task_id = task.id
    await db.flush()

    return {"status": "queued", "document_id": str(document.id)}
