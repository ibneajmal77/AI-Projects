"""Admin endpoints — tenant management, monitoring, audit logs."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.audit import AuditAction, AuditLogger
from app.core.exceptions import http_404
from app.core.security import hash_password
from app.db.repositories.audit_repo import AuditRepository
from app.db.repositories.document_repo import DocumentRepository
from app.db.repositories.tenant_repo import TenantRepository
from app.db.session import get_db
from app.dependencies import CurrentUser, RequireAdmin
from app.models.user import User, UserRole
from app.monitoring.metrics import extraction_accuracy_rate
from app.schemas.api.auth import UserCreateRequest, UserResponse

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/metrics/extraction-accuracy")
async def get_extraction_accuracy(
    window_hours: int = Query(default=24, ge=1, le=168),
    current_user: CurrentUser = Depends(RequireAdmin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    repo = DocumentRepository(db)
    rate = await repo.extraction_success_rate(current_user.tenant_id, window_hours)

    # Update Prometheus gauge
    extraction_accuracy_rate.labels(document_type="all").set(rate)

    alert = rate < settings.EXTRACTION_SUCCESS_RATE_ALERT_THRESHOLD

    return {
        "extraction_success_rate": round(rate, 4),
        "window_hours": window_hours,
        "threshold": settings.EXTRACTION_SUCCESS_RATE_ALERT_THRESHOLD,
        "alert": alert,
        "message": f"{'ALERT: ' if alert else ''}Rate {rate:.1%} {'below' if alert else 'above'} threshold {settings.EXTRACTION_SUCCESS_RATE_ALERT_THRESHOLD:.0%}",
    }


@router.get("/audit-logs")
async def get_audit_logs(
    since_hours: int = Query(default=24, ge=1, le=720),
    action: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: CurrentUser = Depends(RequireAdmin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    since = datetime.now(timezone.utc) - timedelta(hours=since_hours)
    repo = AuditRepository(db)
    logs = await repo.get_for_tenant(
        current_user.tenant_id, since=since, action_filter=action, limit=limit
    )
    return {
        "logs": [
            {
                "id": str(log.id),
                "action": log.action,
                "resource_type": log.resource_type,
                "resource_id": log.resource_id,
                "actor_email": log.actor_email,
                "created_at": log.created_at.isoformat(),
                "event_metadata": log.event_metadata,
            }
            for log in logs
        ],
        "total": len(logs),
    }


@router.post("/users", response_model=UserResponse, status_code=201)
async def create_user(
    payload: UserCreateRequest,
    current_user: CurrentUser = Depends(RequireAdmin),
    db: AsyncSession = Depends(get_db),
) -> User:
    user = User(
        tenant_id=current_user.tenant_id,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        role=payload.role,
    )
    db.add(user)
    await db.flush()

    audit = AuditLogger(db)
    await audit.log(
        AuditAction.USER_CREATED,
        resource_type="user",
        resource_id=str(user.id),
        tenant_id=current_user.tenant_id,
        actor_id=current_user.user_id,
        event_metadata={"email": payload.email, "role": payload.role},
    )
    return user


@router.get("/documents/{document_id}/audit-trail")
async def document_audit_trail(
    document_id: uuid.UUID,
    current_user: CurrentUser = Depends(RequireAdmin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    repo = AuditRepository(db)
    logs = await repo.get_for_document(document_id)
    return {
        "document_id": str(document_id),
        "events": [
            {
                "action": log.action,
                "actor_email": log.actor_email,
                "status_before": log.status_before,
                "status_after": log.status_after,
                "event_metadata": log.event_metadata,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ],
    }
