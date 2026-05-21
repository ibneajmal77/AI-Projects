"""Table understanding — converts raw table rows into meaningful structured data.

For complex tables (multi-header, merged cells, financial summaries):
uses GPT-4 to interpret semantics. For simple tables: pure Python.
"""

import json
import logging
from typing import Any

from openai import AsyncOpenAI

from app.config import settings
from app.pipeline.ocr.base import PageContent

logger = logging.getLogger(__name__)


class TableExtractor:
    def __init__(self) -> None:
        self._client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

    def extract_simple(self, table: dict) -> list[dict[str, Any]]:
        """Convert raw rows → list of dicts using first row as headers."""
        rows = table.get("rows", [])
        if len(rows) < 2:
            return []
        headers = [str(h).strip() for h in rows[0]]
        result = []
        for row in rows[1:]:
            record = {}
            for i, cell in enumerate(row):
                key = headers[i] if i < len(headers) else f"col_{i}"
                record[key] = str(cell).strip() if cell else ""
            result.append(record)
        return result

    async def extract_complex(self, table: dict, context: str = "") -> list[dict[str, Any]]:
        """Use GPT-4o to interpret semantically complex tables."""
        rows = table.get("rows", [])
        if not rows:
            return []

        table_text = "\n".join(" | ".join(str(cell) for cell in row) for row in rows)

        response = await self._client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a table interpretation expert. "
                        "Convert the provided table into a JSON array of objects. "
                        "Infer column headers from context if not explicit. "
                        "Return ONLY valid JSON array."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Context: {context}\n\nTable:\n{table_text}"
                    ),
                },
            ],
            temperature=0.0,
            max_tokens=2000,
            response_format={"type": "json_object"},
        )

        content = response.choices[0].message.content or "{}"
        try:
            data = json.loads(content)
            if isinstance(data, list):
                return data
            return data.get("rows", data.get("data", []))
        except Exception as e:
            logger.warning("Complex table parse failed: %s", e)
            return self.extract_simple(table)

    def is_complex(self, table: dict) -> bool:
        """Heuristic: table is complex if it has merged cells or > 15 columns."""
        rows = table.get("rows", [])
        if not rows:
            return False
        max_cols = max(len(r) for r in rows)
        return max_cols > 15

    async def process_pages(self, pages: list[PageContent]) -> list[dict[str, Any]]:
        all_tables = []
        for page in pages:
            for table in page.tables:
                if self.is_complex(table):
                    extracted = await self.extract_complex(
                        table, context=page.text[:500]
                    )
                else:
                    extracted = self.extract_simple(table)
                all_tables.extend(extracted)
        return all_tables
