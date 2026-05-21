"""Great Expectations statistical validation for extracted data.

Runs field-level statistical checks:
- amounts > 0
- dates are valid and within reasonable range
- percentages between 0 and 100
"""

import logging
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

logger = logging.getLogger(__name__)

# Years we consider valid for document dates
MIN_YEAR = 1900
MAX_YEAR = date.today().year + 10


class GEValidationResult:
    def __init__(self) -> None:
        self.checks_passed: int = 0
        self.checks_failed: int = 0
        self.failures: list[dict[str, str]] = []

    @property
    def success_rate(self) -> float:
        total = self.checks_passed + self.checks_failed
        return self.checks_passed / total if total > 0 else 1.0


class StatisticalValidator:
    """Run statistical sanity checks on extracted numeric and date fields."""

    def validate(self, document_type: str, data: dict[str, Any]) -> GEValidationResult:
        result = GEValidationResult()
        self._check_all_amounts(data, result)
        self._check_all_dates(data, result)
        self._check_all_percentages(data, result)
        return result

    def _check_all_amounts(self, data: dict, result: GEValidationResult) -> None:
        amount_keys = {
            "total_amount", "subtotal", "discount_amount",
            "opening_balance", "closing_balance", "total_credits", "total_debits",
            "contract_value", "total_claimed_amount",
        }
        for key, value in data.items():
            if key not in amount_keys:
                continue
            raw = value.get("value") if isinstance(value, dict) else value
            if raw is None:
                continue
            try:
                amount = Decimal(str(raw).replace(",", ""))
                result.checks_passed += 1
                if amount < 0:
                    result.checks_failed += 1
                    result.failures.append({
                        "field": key,
                        "check": "amount_non_negative",
                        "value": str(raw),
                    })
            except (InvalidOperation, ValueError):
                result.checks_failed += 1
                result.failures.append({
                    "field": key,
                    "check": "amount_parseable",
                    "value": str(raw),
                })

    def _check_all_dates(self, data: dict, result: GEValidationResult) -> None:
        date_keys = {
            "invoice_date", "due_date", "effective_date", "expiry_date",
            "execution_date", "incident_date", "admission_date", "discharge_date",
            "issue_date", "statement_date", "period_from", "period_to", "signature_date",
        }
        for key, value in data.items():
            if key not in date_keys:
                continue
            raw = value.get("value") if isinstance(value, dict) else value
            if raw is None:
                continue
            try:
                from dateutil.parser import parse as parse_date
                parsed = parse_date(str(raw))
                result.checks_passed += 1
                if not (MIN_YEAR <= parsed.year <= MAX_YEAR):
                    result.checks_failed += 1
                    result.failures.append({
                        "field": key,
                        "check": "date_in_range",
                        "value": str(raw),
                    })
            except Exception:
                result.checks_failed += 1
                result.failures.append({
                    "field": key,
                    "check": "date_parseable",
                    "value": str(raw),
                })

    def _check_all_percentages(self, data: dict, result: GEValidationResult) -> None:
        pct_keys = {"sla_uptime_percent", "rate_percent"}
        for key, value in data.items():
            if key not in pct_keys:
                continue
            raw = value.get("value") if isinstance(value, dict) else value
            if raw is None:
                continue
            try:
                pct = float(str(raw).replace("%", ""))
                result.checks_passed += 1
                if not 0 <= pct <= 100:
                    result.checks_failed += 1
                    result.failures.append({
                        "field": key,
                        "check": "percentage_range",
                        "value": str(raw),
                    })
            except ValueError:
                result.checks_failed += 1
                result.failures.append({
                    "field": key,
                    "check": "percentage_parseable",
                    "value": str(raw),
                })
