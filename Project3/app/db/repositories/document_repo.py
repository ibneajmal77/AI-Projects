import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import and_, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document, DocumentStatus


class DocumentRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create(self, **kwargs: Any) -> Document:
        doc = Document(**kwargs)
        self._db.add(doc)
        await self._db.flush()
        return doc

    async def get(self, document_id: uuid.UUID, tenant_id: uuid.UUID) -> Document | None:
        result = await self._db.execute(
            select(Document).where(
                Document.id == document_id,
                Document.tenant_id == tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_hash(self, content_hash: str, tenant_id: uuid.UUID) -> Document | None:
        result = await self._db.execute(
            select(Document).where(
                Document.content_hash == content_hash,
                Document.tenant_id == tenant_id,
                Document.status.not_in([DocumentStatus.FAILED, DocumentStatus.DLQ]),
            )
        )
        return result.scalar_one_or_none()

    async def list_for_tenant(
        self,
        tenant_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        document_type: str | None = None,
    ) -> tuple[list[Document], int]:
        filters = [Document.tenant_id == tenant_id]
        if status:
            filters.append(Document.status == status)
        if document_type:
            filters.append(Document.document_type == document_type)

        count_q = select(func.count()).select_from(Document).where(and_(*filters))
        total = (await self._db.execute(count_q)).scalar_one()

        q = (
            select(Document)
            .where(and_(*filters))
            .order_by(Document.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._db.execute(q)).scalars().all()
        return list(rows), total

    async def get_review_queue(
        self, tenant_id: uuid.UUID, page: int = 1, page_size: int = 20
    ) -> tuple[list[Document], int]:
        filters = [
            Document.tenant_id == tenant_id,
            Document.review_required.is_(True),
            Document.reviewed_by.is_(None),
            Document.status == DocumentStatus.REVIEW_REQUIRED,
        ]
        count_q = select(func.count()).select_from(Document).where(and_(*filters))
        total = (await self._db.execute(count_q)).scalar_one()

        q = (
            select(Document)
            .where(and_(*filters))
            .order_by(Document.overall_confidence.asc(), Document.created_at.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._db.execute(q)).scalars().all()
        return list(rows), total

    async def extraction_success_rate(
        self, tenant_id: uuid.UUID, window_hours: int = 24
    ) -> float:
        """Percentage of completed docs where overall_confidence >= threshold."""
        from app.config import settings
        from datetime import datetime, timezone

        cutoff = datetime.now(timezone.utc) - timedelta(hours=window_hours)
        base = [
            Document.tenant_id == tenant_id,
            Document.status.in_([DocumentStatus.COMPLETED, DocumentStatus.REVIEW_REQUIRED]),
            Document.created_at >= cutoff,
        ]
        total_q = select(func.count()).select_from(Document).where(and_(*base))
        total = (await self._db.execute(total_q)).scalar_one()
        if total == 0:
            return 1.0

        success_q = select(func.count()).select_from(Document).where(
            and_(*base, Document.overall_confidence >= settings.CONFIDENCE_THRESHOLD)
        )
        success = (await self._db.execute(success_q)).scalar_one()
        return success / total
