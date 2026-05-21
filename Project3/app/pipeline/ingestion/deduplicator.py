from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document, DocumentStatus
from app.utils.hashing import sha256_bytes


class DocumentDeduplicator:
    def __init__(self, db: AsyncSession):
        self._db = db

    @staticmethod
    def compute_hash(file_bytes: bytes) -> str:
        return sha256_bytes(file_bytes)

    async def find_duplicate(self, content_hash: str, tenant_id: str) -> Document | None:
        """Return existing document if the same content was already processed for this tenant."""
        result = await self._db.execute(
            select(Document).where(
                Document.content_hash == content_hash,
                Document.tenant_id == tenant_id,
                Document.status.not_in([DocumentStatus.FAILED, DocumentStatus.DLQ]),
            )
        )
        return result.scalar_one_or_none()
