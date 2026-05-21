"""Prometheus metrics for the document intelligence pipeline."""

from prometheus_client import Counter, Gauge, Histogram

# Document lifecycle counters
docs_submitted_total = Counter(
    "docai_documents_submitted_total",
    "Total documents submitted",
    ["tenant_id", "document_type"],
)
docs_completed_total = Counter(
    "docai_documents_completed_total",
    "Total documents successfully processed",
    ["tenant_id", "document_type"],
)
docs_failed_total = Counter(
    "docai_documents_failed_total",
    "Total documents that failed processing",
    ["tenant_id", "failure_reason"],
)
docs_dlq_total = Counter(
    "docai_documents_dlq_total",
    "Total documents moved to dead-letter queue",
    ["tenant_id"],
)
docs_review_required_total = Counter(
    "docai_documents_review_required_total",
    "Total documents flagged for human review",
    ["tenant_id", "document_type"],
)

# Extraction quality
extraction_confidence = Histogram(
    "docai_extraction_confidence",
    "Overall extraction confidence score distribution",
    ["document_type"],
    buckets=[0.1, 0.3, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 1.0],
)
extraction_accuracy_rate = Gauge(
    "docai_extraction_accuracy_rate",
    "Rolling extraction success rate (confidence >= threshold)",
    ["document_type"],
)

# Processing latency
pipeline_duration_seconds = Histogram(
    "docai_pipeline_duration_seconds",
    "End-to-end pipeline processing time",
    ["document_type"],
    buckets=[1, 2, 5, 10, 15, 20, 30, 45, 60],
)
ocr_duration_seconds = Histogram(
    "docai_ocr_duration_seconds",
    "OCR stage duration",
    ["engine"],
    buckets=[0.1, 0.5, 1, 2, 5, 10, 20],
)

# Queue
queue_depth = Gauge("docai_queue_depth", "Current number of documents in processing queue")
dlq_depth = Gauge("docai_dlq_depth", "Current number of documents in dead-letter queue")

# Cost
llm_cost_usd_total = Counter(
    "docai_llm_cost_usd_total",
    "Total LLM API cost in USD",
    ["operation", "document_type"],
)

# OCR engine usage
ocr_engine_used_total = Counter(
    "docai_ocr_engine_used_total",
    "OCR engine selection counts",
    ["engine", "mime_type"],
)
