"""GPT-4o structured extraction engine with repair loop."""

import json
import logging
from typing import Any

from openai import AsyncOpenAI
from pydantic import BaseModel

from app.config import settings
from app.monitoring.cost_tracker import CostTracker
from app.pipeline.extraction.chunker import DocumentChunk
from app.pipeline.extraction.repair import RepairAgent
from app.schemas.extraction import SCHEMA_MAP

logger = logging.getLogger(__name__)


EXTRACTION_SYSTEM_PROMPT = """You are an expert data extraction system for enterprise documents.

Your task: extract structured information from the provided document text.
Return ONLY valid JSON matching the schema described. Include a confidence score (0.0–1.0)
and brief reasoning for each extracted field.

Rules:
- If a field is not present in the document, set its value to null.
- Do not hallucinate values — if you are uncertain, lower the confidence score.
- Confidence < 0.5 means "I guessed". Confidence > 0.9 means "clearly stated in the document".
- For amounts: preserve original currency and format.
- For dates: use ISO 8601 (YYYY-MM-DD) when possible.
"""


class ExtractionResult(BaseModel):
    document_type: str
    raw_json: dict[str, Any]
    parsed_schema: Any | None  # The validated Pydantic schema instance
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    attempt_count: int = 1
    parse_errors: list[str] = []


class DocumentExtractor:
    def __init__(self) -> None:
        self._client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self._repair_agent = RepairAgent()
        self._cost_tracker = CostTracker()

    async def extract(
        self,
        chunks: list[DocumentChunk],
        document_type: str,
        doc_id: str | None = None,
    ) -> ExtractionResult:
        schema_cls = SCHEMA_MAP.get(document_type)
        if not schema_cls:
            raise ValueError(f"No extraction schema for document type: {document_type}")

        schema_json = json.dumps(schema_cls.model_json_schema(), indent=2)
        total_input_tokens = 0
        total_output_tokens = 0
        all_chunk_results: list[dict] = []

        for chunk in chunks:
            result = await self._extract_chunk(
                chunk=chunk,
                document_type=document_type,
                schema_json=schema_json,
                doc_id=doc_id,
            )
            total_input_tokens += result.input_tokens
            total_output_tokens += result.output_tokens
            all_chunk_results.append(result.raw_json)

        # Merge multi-chunk results
        if len(all_chunk_results) == 1:
            merged = all_chunk_results[0]
        else:
            from app.pipeline.extraction.merger import ChunkMerger
            merged = ChunkMerger().merge(all_chunk_results, document_type)

        # Parse into schema
        parsed = None
        parse_errors = []
        try:
            parsed = schema_cls.model_validate(merged)
        except Exception as e:
            parse_errors.append(str(e))

        cost_usd = self._cost_tracker.compute_cost(total_input_tokens, total_output_tokens)
        return ExtractionResult(
            document_type=document_type,
            raw_json=merged,
            parsed_schema=parsed,
            input_tokens=total_input_tokens,
            output_tokens=total_output_tokens,
            cost_usd=cost_usd,
            parse_errors=parse_errors,
        )

    async def _extract_chunk(
        self,
        chunk: DocumentChunk,
        document_type: str,
        schema_json: str,
        doc_id: str | None = None,
    ) -> "ExtractionResult":
        user_prompt = (
            f"Document type: {document_type}\n"
            f"Pages: {chunk.page_numbers} (chunk {chunk.chunk_index + 1}/{chunk.total_chunks})\n\n"
            f"Schema to extract:\n{schema_json}\n\n"
            f"Document text:\n{chunk.text}"
        )

        raw_json: dict = {}
        input_tokens = 0
        output_tokens = 0

        for attempt in range(1, settings.MAX_EXTRACTION_RETRIES + 1):
            try:
                response = await self._client.chat.completions.create(
                    model=settings.OPENAI_MODEL,
                    messages=[
                        {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=settings.OPENAI_TEMPERATURE,
                    max_tokens=settings.OPENAI_MAX_TOKENS,
                    response_format={"type": "json_object"},
                )
                content = response.choices[0].message.content or "{}"
                usage = response.usage
                if usage:
                    input_tokens = usage.prompt_tokens
                    output_tokens = usage.completion_tokens
                    self._cost_tracker.record(
                        doc_id=doc_id,
                        operation=f"extract_attempt_{attempt}",
                        input_tokens=input_tokens,
                        output_tokens=output_tokens,
                    )
                raw_json = json.loads(content)
                break
            except json.JSONDecodeError as e:
                logger.warning("Extraction attempt %d parse failure: %s", attempt, e)
                if attempt < settings.MAX_EXTRACTION_RETRIES:
                    user_prompt = await self._repair_agent.build_repair_prompt(
                        original_prompt=user_prompt,
                        bad_output=content,
                        error=str(e),
                    )
            except Exception as e:
                logger.error("Extraction attempt %d error: %s", attempt, e)
                if attempt == settings.MAX_EXTRACTION_RETRIES:
                    raise

        cost_usd = self._cost_tracker.compute_cost(input_tokens, output_tokens)
        return ExtractionResult(
            document_type=document_type,
            raw_json=raw_json,
            parsed_schema=None,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost_usd,
        )
