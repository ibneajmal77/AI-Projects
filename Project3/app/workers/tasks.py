"""Celery tasks for async document processing."""

import asyncio
import logging
import uuid

from celery import Task
from celery.exceptions import MaxRetriesExceededError

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def run_async(coro):
    """Run an async coroutine from a synchronous Celery task."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


class DocumentTask(Task):
    """Base task class with DB session lifecycle management."""
    abstract = True

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        logger.error("Task %s failed: %s", task_id, exc)

    def on_retry(self, exc, task_id, args, kwargs, einfo):
        logger.warning("Task %s retrying: %s", task_id, exc)


@celery_app.task(
    bind=True,
    base=DocumentTask,
    name="app.workers.tasks.process_document",
    max_retries=3,
    default_retry_delay=15,
)
def process_document(self: DocumentTask, document_id: str) -> dict:
    """Process a single document through the full pipeline."""
    return run_async(_process_document_async(self, document_id))


@celery_app.task(
    bind=True,
    base=DocumentTask,
    name="app.workers.tasks.process_document_high_priority",
    max_retries=3,
    default_retry_delay=5,
)
def process_document_high_priority(self: DocumentTask, document_id: str) -> dict:
    return run_async(_process_document_async(self, document_id))


@celery_app.task(
    bind=True,
    base=DocumentTask,
    name="app.workers.tasks.handle_dlq",
)
def handle_dlq(self: DocumentTask, document_id: str, error: str) -> dict:
    """Mark document as DLQ and alert ops."""
    return run_async(_handle_dlq_async(document_id, error))


async def _process_document_async(task: DocumentTask, document_id: str) -> dict:
    from app.db.session import AsyncSessionLocal
    from app.models.document import Document, DocumentStatus
    from app.pipeline.orchestrator import DocumentPipeline

    async with AsyncSessionLocal() as db:
        from sqlalchemy import select

        result = await db.execute(
            select(Document).where(Document.id == uuid.UUID(document_id))
        )
        document = result.scalar_one_or_none()

        if not document:
            raise ValueError(f"Document {document_id} not found")

        # Update Celery task ID for tracking
        document.celery_task_id = task.request.id
        await db.flush()

        try:
            pipeline = DocumentPipeline(db=db)
            pipeline_result = await pipeline.run(document)
            await db.commit()
            return {"status": pipeline_result.status, "document_id": document_id}

        except Exception as exc:
            await db.rollback()
            retry_count = task.request.retries
            max_retries = task.max_retries or 3

            if retry_count < max_retries:
                # Increment document retry count
                async with AsyncSessionLocal() as db2:
                    result2 = await db2.execute(
                        select(Document).where(Document.id == uuid.UUID(document_id))
                    )
                    doc2 = result2.scalar_one_or_none()
                    if doc2:
                        doc2.retry_count += 1
                        doc2.error_message = str(exc)[:2000]
                    await db2.commit()

                raise task.retry(exc=exc, countdown=15 * (retry_count + 1))
            else:
                # All retries exhausted → DLQ
                handle_dlq.apply_async(
                    args=[document_id, str(exc)],
                    queue="low",
                )
                raise


async def _handle_dlq_async(document_id: str, error: str) -> dict:
    from app.db.session import AsyncSessionLocal
    from app.models.document import Document, DocumentStatus
    from app.monitoring.metrics import dlq_depth

    async with AsyncSessionLocal() as db:
        from sqlalchemy import select

        result = await db.execute(
            select(Document).where(Document.id == uuid.UUID(document_id))
        )
        document = result.scalar_one_or_none()

        if document:
            document.status = DocumentStatus.DLQ
            document.error_message = f"DLQ after {document.retry_count} retries: {error[:1000]}"
            await db.commit()

        dlq_depth.inc()
        logger.error("Document %s moved to DLQ: %s", document_id, error[:200])
        return {"status": "dlq", "document_id": document_id}
