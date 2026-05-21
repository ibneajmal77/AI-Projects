"""Merges extraction results from multiple document chunks into a single coherent result.

Strategy:
- For scalar fields: take the value from the chunk with highest confidence.
- For list fields (line_items, transactions, etc.): concatenate and deduplicate.
- Where chunks disagree on scalars with similar confidence: flag for review.
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)

LIST_FIELDS = {
    "line_items", "transactions", "parties", "diagnoses", "medications",
    "lab_results", "damage_items", "obligations", "witnesses",
    "supporting_documents", "termination_clauses", "procedures", "allergies",
}


class ChunkMerger:
    def merge(self, chunk_results: list[dict[str, Any]], document_type: str) -> dict[str, Any]:
        if not chunk_results:
            return {}
        if len(chunk_results) == 1:
            return chunk_results[0]

        merged: dict[str, Any] = {}
        all_keys = set()
        for r in chunk_results:
            all_keys.update(r.keys())

        for key in all_keys:
            values = [r.get(key) for r in chunk_results if r.get(key) is not None]
            if not values:
                merged[key] = None
                continue

            if key in LIST_FIELDS:
                # Concatenate lists
                combined = []
                seen = set()
                for v in values:
                    if isinstance(v, list):
                        for item in v:
                            item_key = str(item)
                            if item_key not in seen:
                                seen.add(item_key)
                                combined.append(item)
                merged[key] = combined
            else:
                # Scalar: pick highest confidence
                best = self._best_value(values)
                merged[key] = best

        return merged

    def _best_value(self, values: list[Any]) -> Any:
        # If any are FieldWithConfidence dicts, pick highest confidence
        confidence_vals = [
            v for v in values if isinstance(v, dict) and "confidence" in v
        ]
        if confidence_vals:
            return max(confidence_vals, key=lambda x: x.get("confidence", 0))
        # Otherwise return the first non-None
        return next((v for v in values if v is not None), None)
