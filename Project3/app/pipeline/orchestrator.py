"""Main pipeline orchestrator — coordinates all stages for a single document.

Stages:
  1. Download file from storage
  2. OCR (engine auto-selected per MIME type)
  3. PII masking per page (GDPR/HIPAA scope)
  4. Classification
  5. Chunk long documents by page boundary
  6. LLM extraction (with repair loop)
  7. Table extraction
  8. Pydantic + business rule validation
  9. Statistical (GE-style) validation
  10. Confidence scoring
  11. Persist results to DB
  12. Route to human review queue if needed
"""

import logging
import time
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.audit import AuditAction, AuditLogger
from app.models.document import Document, DocumentStatus
from app.monitoring import metrics
from app.pipeline.classification.classifier import DocumentClassifier
from app.pipeline.confidence.scorer import ConfidenceScorer
from app.pipeline.extraction.chunker import DocumentChunker
from app.pipeline.extraction.extractor import DocumentExtractor
from app.pipeline.ingestion.storage import get_storage_client
from app.pipeline.ocr.base import OCRResult
from app.pipeline.ocr.router import OCRRouter
from app.pipeline.pii.anonymizer import PIIAnonymizer, PIIResult
from app.pipeline.tables.table_extractor import TableExtractor
from app.pipeline.validation.ge_validator import StatisticalValidator
from app.pipeline.validation.pydantic_validator import SchemaValidator

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    document_id: str
    status: str
    document_type: str | None = None
    extracted_data: dict[str, Any] | None = None
    confidence_scores: dict[str, float] | None = None
    overall_confidence: float | None = None
    low_confidence_fields: list[str] | None = None
    review_required: bool = False
    pii_detected: bool = False
    pii_entities: list[dict] | None = None
    ocr_engine: str | None = None
    page_count: int | None = None
    llm_input_tokens: int = 0
    llm_output_tokens: int = 0
    llm_cost_usd: float = 0.0
    error_message: str | None = None
    ocr_duration_ms: int = 0
    extraction_duration_ms: int = 0
    total_duration_ms: int = 0


class DocumentPipeline:
    def __init__(self, db: AsyncSession, cloud_provider: str = "azure") -> None:
        self._db = db
        self._storage = get_storage_client()
        self._ocr_router = OCRRouter(cloud_provider=cloud_provider)
        self._pii = PIIAnonymizer()
        self._classifier = DocumentClassifier()
        self._chunker = DocumentChunker()
        self._extractor = DocumentExtractor()
        self._table_extractor = TableExtractor()
        self._pydantic_validator = SchemaValidator()
        self._ge_validator = StatisticalValidator()
        self._confidence_scorer = ConfidenceScorer()
        self._audit = AuditLogger(db)

    async def run(self, document: Document) -> PipelineResult:
        pipeline_start = time.monotonic()
        doc_id = str(document.id)
        tenant_id = str(document.tenant_id)
        result = PipelineResult(document_id=doc_id, status=DocumentStatus.FAILED)

        try:
            # ── Stage 1: Download ──────────────────────────────────────────────
            await self._update_status(document, DocumentStatus.OCR_PROCESSING)
            file_bytes = await self._storage.download(document.storage_path)

            # ── Stage 2: OCR ───────────────────────────────────────────────────
            ocr_start = time.monotonic()
            ocr_result = await self._ocr_router.extract(file_bytes, document.mime_type)
            ocr_ms = int((time.monotonic() - ocr_start) * 1000)

            result.ocr_engine = ocr_result.engine
            result.page_count = ocr_result.total_pages
            result.ocr_duration_ms = ocr_ms

            metrics.ocr_engine_used_total.labels(
                engine=ocr_result.engine, mime_type=document.mime_type
            ).inc()
            metrics.ocr_duration_seconds.labels(engine=ocr_result.engine).observe(ocr_ms / 1000)

            await self._audit.log(
                AuditAction.DOC_OCR_COMPLETED, "document", doc_id,
                document_id=document.id,
                event_metadata={"engine": ocr_result.engine, "pages": ocr_result.total_pages},
            )

            # ── Stage 3: PII masking — applied per page to preserve boundaries ─
            all_pii_entities: list[dict] = []
            for page in ocr_result.pages:
                pii_result = self._pii.analyze_and_mask(page.text)
                page.text = pii_result.masked_text
                all_pii_entities.extend(pii_result.entities_found)

            # Rebuild full_text from masked pages
            ocr_result.full_text = "\n\n".join(p.text for p in ocr_result.pages if p.text)

            result.pii_detected = len(all_pii_entities) > 0
            result.pii_entities = all_pii_entities if all_pii_entities else None

            if result.pii_detected:
                await self._audit.log(
                    AuditAction.PII_DETECTED, "document", doc_id,
                    document_id=document.id,
                    event_metadata={"entity_count": len(all_pii_entities)},
                )

            # ── Stage 4: Classification ────────────────────────────────────────
            await self._update_status(document, DocumentStatus.CLASSIFYING)
            classification = await self._classifier.classify(
                ocr_result.full_text, doc_id=doc_id
            )
            doc_type = classification.document_type

            document.document_type = doc_type
            document.classification_confidence = classification.confidence
            await self._db.flush()

            await self._audit.log(
                AuditAction.DOC_CLASSIFIED, "document", doc_id,
                document_id=document.id,
                event_metadata={"type": doc_type, "confidence": classification.confidence},
            )

            if doc_type == "unknown":
                return await self._handle_unknown_type(document, result, pipeline_start)

            # ── Stage 5: Chunk ─────────────────────────────────────────────────
            chunks = self._chunker.chunk(ocr_result)

            # ── Stage 6: LLM Extraction ────────────────────────────────────────
            await self._update_status(document, DocumentStatus.EXTRACTING)
            extraction_start = time.monotonic()
            extraction = await self._extractor.extract(chunks, doc_type, doc_id=doc_id)
            extraction_ms = int((time.monotonic() - extraction_start) * 1000)

            result.llm_input_tokens = extraction.input_tokens
            result.llm_output_tokens = extraction.output_tokens
            result.llm_cost_usd = extraction.cost_usd
            result.extraction_duration_ms = extraction_ms

            metrics.llm_cost_usd_total.labels(
                operation="extraction", document_type=doc_type
            ).inc(extraction.cost_usd)

            await self._audit.log(
                AuditAction.DOC_EXTRACTED, "document", doc_id,
                document_id=document.id,
                event_metadata={
                    "input_tokens": extraction.input_tokens,
                    "output_tokens": extraction.output_tokens,
                    "cost_usd": round(extraction.cost_usd, 6),
                    "parse_errors": extraction.parse_errors,
                },
            )

            # ── Stage 7: Table extraction ──────────────────────────────────────
            if ocr_result.has_tables:
                tables = await self._table_extractor.process_pages(ocr_result.pages)
                if tables and extraction.raw_json.get("line_items") is None:
                    extraction.raw_json["line_items"] = tables

            # ── Stage 8: Validation ────────────────────────────────────────────
            await self._update_status(document, DocumentStatus.VALIDATING)
            validation = self._pydantic_validator.validate(doc_type, extraction.raw_json)
            ge_result = self._ge_validator.validate(doc_type, extraction.raw_json)

            await self._audit.log(
                AuditAction.DOC_VALIDATED, "document", doc_id,
                document_id=document.id,
                event_metadata={
                    "pydantic_valid": validation.is_valid,
                    "ge_success_rate": round(ge_result.success_rate, 3),
                    "biz_rule_violations": len(validation.business_rule_violations),
                },
            )

            # ── Stage 9: Confidence scoring ────────────────────────────────────
            score = self._confidence_scorer.score(
                extraction.raw_json,
                doc_type,
                business_rule_violations=validation.business_rule_violations,
            )

            result.extracted_data = extraction.raw_json
            result.confidence_scores = score.per_field_scores
            result.overall_confidence = score.overall_confidence
            result.low_confidence_fields = score.low_confidence_fields
            result.review_required = score.needs_review

            metrics.extraction_confidence.labels(document_type=doc_type).observe(
                score.overall_confidence
            )

            # ── Stage 10: Route to review ─────────────────────────────────────
            final_status = DocumentStatus.COMPLETED
            if result.review_required:
                final_status = DocumentStatus.REVIEW_REQUIRED
                metrics.docs_review_required_total.labels(
                    tenant_id=tenant_id, document_type=doc_type
                ).inc()
                await self._audit.log(
                    AuditAction.DOC_REVIEW_REQUIRED, "document", doc_id,
                    document_id=document.id,
                    event_metadata={
                        "overall_confidence": score.overall_confidence,
                        "low_fields": score.low_confidence_fields,
                    },
                )

            result.status = final_status
            total_ms = int((time.monotonic() - pipeline_start) * 1000)
            result.total_duration_ms = total_ms

            await self._persist_result(document, result, final_status)

            metrics.docs_completed_total.labels(
                tenant_id=tenant_id, document_type=doc_type
            ).inc()
            metrics.pipeline_duration_seconds.labels(document_type=doc_type).observe(
                total_ms / 1000
            )

            await self._audit.log(
                AuditAction.DOC_COMPLETED if final_status == DocumentStatus.COMPLETED
                else AuditAction.DOC_REVIEW_REQUIRED,
                "document",
                doc_id,
                document_id=document.id,
                status_before=DocumentStatus.EXTRACTING,
                status_after=final_status,
            )

            return result

        except Exception as e:
            logger.error("Pipeline failed for document %s: %s", doc_id, e, exc_info=True)
            result.status = DocumentStatus.FAILED
            result.error_message = str(e)
            result.total_duration_ms = int((time.monotonic() - pipeline_start) * 1000)

            document.status = DocumentStatus.FAILED
            document.error_message = str(e)[:2000]
            await self._db.flush()

            metrics.docs_failed_total.labels(
                tenant_id=tenant_id, failure_reason=type(e).__name__
            ).inc()
            await self._audit.log(
                AuditAction.DOC_FAILED, "document", doc_id,
                document_id=document.id,
                event_metadata={"error": str(e)[:500]},
            )
            raise

    async def _update_status(self, document: Document, status: str) -> None:
        document.status = status
        await self._db.flush()

    async def _persist_result(
        self, document: Document, result: PipelineResult, final_status: str
    ) -> None:
        document.status = final_status
        document.extracted_data = result.extracted_data
        document.confidence_scores = result.confidence_scores
        document.overall_confidence = result.overall_confidence
        document.low_confidence_fields = result.low_confidence_fields
        document.review_required = result.review_required
        document.pii_detected = result.pii_detected
        document.pii_entities_found = result.pii_entities
        document.ocr_engine_used = result.ocr_engine
        document.page_count = result.page_count
        document.llm_input_tokens = result.llm_input_tokens
        document.llm_output_tokens = result.llm_output_tokens
        document.llm_cost_usd = result.llm_cost_usd
        document.ocr_duration_ms = result.ocr_duration_ms
        document.extraction_duration_ms = result.extraction_duration_ms
        document.total_duration_ms = result.total_duration_ms
        await self._db.flush()

    async def _handle_unknown_type(
        self, document: Document, result: PipelineResult, start: float
    ) -> PipelineResult:
        document.status = DocumentStatus.REVIEW_REQUIRED
        document.review_required = True
        document.total_duration_ms = int((time.monotonic() - start) * 1000)
        await self._db.flush()
        result.status = DocumentStatus.REVIEW_REQUIRED
        result.review_required = True
        result.document_type = "unknown"
        return result
