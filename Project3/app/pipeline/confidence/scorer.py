"""Confidence scoring and calibration.

The LLM self-reports confidence per field. This module:
1. Collects all per-field confidence scores.
2. Applies doc-type calibration adjustments (LLMs tend to over-report confidence on noisy scans).
3. Computes overall_confidence as a weighted average.
4. Identifies low-confidence fields that need human review.
5. Adjusts confidence downward when business rule violations are detected.
"""

from dataclasses import dataclass, field
from typing import Any

from app.config import settings

# Calibration factors per document type — empirically derived from review data.
# Values < 1.0 = LLM over-reports confidence for this doc type.
CALIBRATION = {
    "invoice": 0.95,
    "contract": 0.90,
    "medical_note": 0.85,
    "claim_form": 0.88,
    "kyc": 0.92,
    "bank_statement": 0.93,
    "unknown": 0.75,
}

# Field importance weights — critical fields affect overall confidence more.
FIELD_WEIGHTS: dict[str, float] = {
    # Invoice
    "total_amount": 2.0, "invoice_number": 1.5, "vendor_name": 1.5, "invoice_date": 1.5,
    # Bank statement
    "closing_balance": 2.0, "account_number": 1.5,
    # KYC
    "document_number": 2.0, "full_name": 1.5, "expiry_date": 1.5,
    # Claim
    "total_claimed_amount": 2.0, "policy_number": 1.5, "incident_date": 1.5,
    # Medical
    "diagnoses": 1.5, "patient_id": 1.5,
    # Contract
    "effective_date": 1.5, "parties": 1.5,
}


@dataclass
class ScoringResult:
    overall_confidence: float
    per_field_scores: dict[str, float]
    low_confidence_fields: list[str]
    calibration_factor: float
    needs_review: bool


class ConfidenceScorer:
    def score(
        self,
        extracted_data: dict[str, Any],
        document_type: str,
        business_rule_violations: list[Any] | None = None,
    ) -> ScoringResult:
        calibration = CALIBRATION.get(document_type, 0.80)
        per_field_scores: dict[str, float] = {}

        self._collect_scores(extracted_data, per_field_scores)

        # Apply calibration
        per_field_scores = {
            k: round(v * calibration, 4) for k, v in per_field_scores.items()
        }

        # Penalize fields with business rule violations
        if business_rule_violations:
            for violation in business_rule_violations:
                field = getattr(violation, "field", None)
                if field and field in per_field_scores:
                    per_field_scores[field] = min(per_field_scores[field], 0.50)

        # Compute weighted average
        overall = self._weighted_average(per_field_scores)

        threshold = settings.CONFIDENCE_THRESHOLD
        low_fields = [f for f, s in per_field_scores.items() if s < threshold]

        return ScoringResult(
            overall_confidence=round(overall, 4),
            per_field_scores=per_field_scores,
            low_confidence_fields=low_fields,
            calibration_factor=calibration,
            needs_review=overall < threshold or len(low_fields) > 0,
        )

    def _collect_scores(self, data: dict[str, Any], scores: dict[str, float]) -> None:
        for key, value in data.items():
            if isinstance(value, dict) and "confidence" in value:
                try:
                    scores[key] = float(value["confidence"])
                except (TypeError, ValueError):
                    scores[key] = 0.5
            elif isinstance(value, list):
                # Average confidence of list items
                item_scores = []
                for item in value:
                    if isinstance(item, dict) and "confidence" in item:
                        try:
                            item_scores.append(float(item["confidence"]))
                        except (TypeError, ValueError):
                            pass
                if item_scores:
                    scores[key] = sum(item_scores) / len(item_scores)

    def _weighted_average(self, scores: dict[str, float]) -> float:
        if not scores:
            return 0.0
        total_weight = 0.0
        weighted_sum = 0.0
        for field_name, score in scores.items():
            weight = FIELD_WEIGHTS.get(field_name, 1.0)
            weighted_sum += score * weight
            total_weight += weight
        return weighted_sum / total_weight if total_weight > 0 else 0.0
