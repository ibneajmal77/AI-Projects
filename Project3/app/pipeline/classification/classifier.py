"""GPT-4o document type classifier with structured output."""

import json
import logging

from openai import AsyncOpenAI
from pydantic import BaseModel

from app.config import settings
from app.models.document import DocumentType
from app.monitoring.cost_tracker import CostTracker

logger = logging.getLogger(__name__)


class ClassificationResult(BaseModel):
    document_type: str
    confidence: float
    reasoning: str


CLASSIFICATION_SYSTEM_PROMPT = """You are a document classification expert for financial, legal, and healthcare industries.

Classify the document into exactly one of these types:
- invoice: Bills, invoices, purchase orders, receipts
- contract: Legal agreements, NDAs, employment contracts, service agreements, leases
- medical_note: Clinical notes, discharge summaries, lab reports, prescriptions, referrals
- claim_form: Insurance claim forms, loss notices, accident reports
- kyc: Passports, national IDs, driver's licenses, utility bills (proof of address)
- bank_statement: Bank account statements, transaction histories

Respond with JSON only: {"document_type": "...", "confidence": 0.0-1.0, "reasoning": "..."}.
If you cannot classify with confidence > 0.5, use "unknown" as the type.
"""


class DocumentClassifier:
    def __init__(self) -> None:
        self._client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self._cost_tracker = CostTracker()

    async def classify(self, text_sample: str, doc_id: str | None = None) -> ClassificationResult:
        # Use first ~2000 chars — classification doesn't need the full document
        sample = text_sample[:2000]

        response = await self._client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": CLASSIFICATION_SYSTEM_PROMPT},
                {"role": "user", "content": f"Classify this document:\n\n{sample}"},
            ],
            temperature=0.0,
            max_tokens=200,
            response_format={"type": "json_object"},
        )

        content = response.choices[0].message.content or "{}"
        usage = response.usage

        # Track cost
        if usage:
            self._cost_tracker.record(
                doc_id=doc_id,
                operation="classify",
                input_tokens=usage.prompt_tokens,
                output_tokens=usage.completion_tokens,
            )

        try:
            data = json.loads(content)
            doc_type = data.get("document_type", "unknown")
            # Normalize to known types
            if doc_type not in {t.value for t in DocumentType}:
                doc_type = "unknown"
            return ClassificationResult(
                document_type=doc_type,
                confidence=float(data.get("confidence", 0.5)),
                reasoning=data.get("reasoning", ""),
            )
        except (json.JSONDecodeError, ValueError) as e:
            logger.error("Classification parse error: %s", e)
            return ClassificationResult(
                document_type="unknown", confidence=0.0, reasoning=str(e)
            )
