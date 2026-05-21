"""LLM API cost tracking with per-document attribution.

Pricing (as of 2025-Q2, gpt-4o):
  Input:  $2.50 / 1M tokens
  Output: $10.00 / 1M tokens
"""

import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

# Model pricing table (USD per 1M tokens)
PRICING: dict[str, dict[str, float]] = {
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gpt-4-turbo": {"input": 10.00, "output": 30.00},
}


@dataclass
class CostEntry:
    doc_id: str | None
    operation: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


class CostTracker:
    def __init__(self, model: str = "gpt-4o") -> None:
        self._model = model
        self._session_entries: list[CostEntry] = []

    def record(
        self,
        doc_id: str | None,
        operation: str,
        input_tokens: int,
        output_tokens: int,
    ) -> float:
        cost = self.compute_cost(input_tokens, output_tokens)
        entry = CostEntry(
            doc_id=doc_id,
            operation=operation,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
        )
        self._session_entries.append(entry)
        logger.debug(
            "Cost: op=%s doc=%s in=%d out=%d usd=%.4f",
            operation, doc_id, input_tokens, output_tokens, cost,
        )
        return cost

    def compute_cost(self, input_tokens: int, output_tokens: int) -> float:
        pricing = PRICING.get(self._model, PRICING["gpt-4o"])
        return (input_tokens / 1_000_000) * pricing["input"] + \
               (output_tokens / 1_000_000) * pricing["output"]

    def session_total_usd(self) -> float:
        return sum(e.cost_usd for e in self._session_entries)

    def doc_total_usd(self, doc_id: str) -> float:
        return sum(e.cost_usd for e in self._session_entries if e.doc_id == doc_id)
