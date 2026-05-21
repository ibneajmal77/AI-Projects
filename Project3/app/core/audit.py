import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog


class AuditLogger:
    """Write immutable audit log entries for compliance."""

    def __init__(self, db: AsyncSession):
        self._db = db

    async def log(
        self,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        tenant_id: uuid.UUID | None = None,
        actor_id: uuid.UUID | None = None,
        actor_email: str | None = None,
        actor_ip: str | None = None,
        document_id: uuid.UUID | None = None,
        event_metadata: dict[str, Any] | None = None,
        status_before: str | None = None,
        status_after: str | None = None,
        request_id: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        entry = AuditLog(
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id) if resource_id else None,
            tenant_id=tenant_id,
            actor_id=actor_id,
            actor_email=actor_email,
            actor_ip=actor_ip,
            document_id=document_id,
            event_metadata=event_metadata,
            status_before=status_before,
            status_after=status_after,
            request_id=request_id,
            user_agent=user_agent,
        )
        self._db.add(entry)
        # Flush immediately so the audit entry persists even if the outer txn rolls back
        await self._db.flush()


# Action constants — prevents typos across the codebase
class AuditAction:
    USER_LOGIN = "user.login"
    USER_LOGOUT = "user.logout"
    USER_CREATED = "user.created"
    USER_UPDATED = "user.updated"
    USER_DELETED = "user.deleted"

    DOC_SUBMITTED = "document.submitted"
    DOC_QUEUED = "document.queued"
    DOC_OCR_STARTED = "document.ocr_started"
    DOC_OCR_COMPLETED = "document.ocr_completed"
    DOC_CLASSIFIED = "document.classified"
    DOC_EXTRACTED = "document.extracted"
    DOC_VALIDATED = "document.validated"
    DOC_REVIEW_REQUIRED = "document.review_required"
    DOC_REVIEWED = "document.reviewed"
    DOC_COMPLETED = "document.completed"
    DOC_FAILED = "document.failed"
    DOC_DLQ = "document.dlq"
    DOC_DOWNLOADED = "document.downloaded"
    DOC_DELETED = "document.deleted"
    DOC_DUPLICATE_REJECTED = "document.duplicate_rejected"

    PII_DETECTED = "pii.detected"
    PII_MASKED = "pii.masked"

    TENANT_CREATED = "tenant.created"
    TENANT_UPDATED = "tenant.updated"
