import uuid
from enum import Enum as PyEnum

from sqlalchemy import Boolean, Float, Integer, JSON, String, Text, Uuid
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class DocumentStatus(str, PyEnum):
    PENDING = "pending"
    QUEUED = "queued"
    OCR_PROCESSING = "ocr_processing"
    CLASSIFYING = "classifying"
    EXTRACTING = "extracting"
    VALIDATING = "validating"
    REVIEW_REQUIRED = "review_required"
    COMPLETED = "completed"
    FAILED = "failed"
    DLQ = "dlq"  # Dead-letter — exhausted all retries


class DocumentType(str, PyEnum):
    INVOICE = "invoice"
    CONTRACT = "contract"
    MEDICAL_NOTE = "medical_note"
    CLAIM_FORM = "claim_form"
    KYC = "kyc"
    BANK_STATEMENT = "bank_statement"
    UNKNOWN = "unknown"


class Document(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "documents"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    submitted_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # File metadata
    original_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    storage_path: Mapped[str] = mapped_column(String(1024), nullable=False)

    # Processing state
    status: Mapped[str] = mapped_column(
        String(30), default=DocumentStatus.PENDING, nullable=False, index=True
    )
    celery_task_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Classification
    document_type: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    classification_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    # OCR
    ocr_engine_used: Mapped[str | None] = mapped_column(String(50), nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ocr_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Extraction — JSON works on all databases; JSONB used in the Alembic migration for PostgreSQL
    extracted_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    confidence_scores: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    overall_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    low_confidence_fields: Mapped[list | None] = mapped_column(JSON, nullable=True)
    pii_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pii_entities_found: Mapped[list | None] = mapped_column(JSON, nullable=True)

    # Human review
    review_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # Cost tracking
    llm_input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    llm_output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    llm_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    # Processing time (ms)
    ocr_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extraction_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Relationships
    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="documents")  # noqa: F821
    audit_logs: Mapped[list["AuditLog"]] = relationship("AuditLog", back_populates="document")  # noqa: F821
