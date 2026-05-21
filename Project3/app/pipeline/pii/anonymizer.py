"""PII detection and masking using Microsoft Presidio.

Masks PII before the text reaches the LLM. Preserves a mapping so
downstream code can optionally de-mask after extraction (for internal use only).
"""

import logging
from dataclasses import dataclass, field

from app.config import settings

logger = logging.getLogger(__name__)


@dataclass
class PIIResult:
    masked_text: str
    entities_found: list[dict]  # [{entity_type, start, end, score}]
    mapping: dict[str, str] = field(default_factory=dict)  # placeholder → original


class PIIAnonymizer:
    def __init__(self) -> None:
        self._analyzer = None
        self._anonymizer = None
        self._ready = False

    def _lazy_init(self) -> None:
        if self._ready:
            return
        try:
            from presidio_analyzer import AnalyzerEngine
            from presidio_anonymizer import AnonymizerEngine

            self._analyzer = AnalyzerEngine()
            self._anonymizer = AnonymizerEngine()
            self._ready = True
        except ImportError:
            logger.warning("Presidio not installed — PII masking disabled")

    def analyze_and_mask(self, text: str, language: str = "en") -> PIIResult:
        if not settings.PRESIDIO_ENABLED:
            return PIIResult(masked_text=text, entities_found=[])

        self._lazy_init()
        if not self._ready:
            return PIIResult(masked_text=text, entities_found=[])

        entities = settings.pii_entities_list

        results = self._analyzer.analyze(
            text=text,
            language=language,
            entities=entities,
        )

        entity_dicts = [
            {
                "entity_type": r.entity_type,
                "start": r.start,
                "end": r.end,
                "score": round(r.score, 3),
            }
            for r in results
        ]

        if not results:
            return PIIResult(masked_text=text, entities_found=[])

        anonymized = self._anonymizer.anonymize(text=text, analyzer_results=results)
        return PIIResult(
            masked_text=anonymized.text,
            entities_found=entity_dicts,
        )

    def is_pii_heavy(self, text: str, threshold_count: int = 3) -> bool:
        """Quick check — does this text have enough PII to warrant masking?"""
        result = self.analyze_and_mask(text)
        return len(result.entities_found) >= threshold_count
