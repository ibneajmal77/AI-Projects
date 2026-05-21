import uuid
from datetime import datetime

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog


class AuditRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_for_document(
        self, document_id: uuid.UUID, limit: int = 50
    ) -> list[AuditLog]:
        result = await self._db.execute(
            select(AuditLog)
            .where(AuditLog.document_id == document_id)
            .order_by(AuditLog.created_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_for_tenant(
        self,
        tenant_id: uuid.UUID,
        since: datetime | None = None,
        action_filter: str | None = None,
        limit: int = 100,
    ) -> list[AuditLog]:
        filters = [AuditLog.tenant_id == tenant_id]
        if since:
            filters.append(AuditLog.created_at >= since)
        if action_filter:
            filters.append(AuditLog.action == action_filter)

        result = await self._db.execute(
            select(AuditLog)
            .where(and_(*filters))
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
