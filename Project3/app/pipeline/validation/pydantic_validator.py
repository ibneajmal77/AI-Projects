"""Pydantic v2 schema validation + business rule validation."""

from typing import Any

from pydantic import ValidationError as PydanticValidationError

from app.pipeline.validation.business_rules import BusinessRuleValidator, BusinessRuleViolation
from app.schemas.extraction import SCHEMA_MAP


class ValidationResult:
    def __init__(self) -> None:
        self.is_valid: bool = True
        self.pydantic_errors: list[dict] = []
        self.business_rule_violations: list[BusinessRuleViolation] = []

    def add_pydantic_errors(self, errors: list[dict]) -> None:
        self.pydantic_errors = errors
        if errors:
            self.is_valid = False

    def add_violations(self, violations: list[BusinessRuleViolation]) -> None:
        self.business_rule_violations = violations
        # Business rule violations flag for review but don't hard-fail
        # (they affect confidence, not validity)

    def as_dict(self) -> dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "pydantic_errors": self.pydantic_errors,
            "business_rule_violations": [str(v) for v in self.business_rule_violations],
        }


class SchemaValidator:
    def __init__(self) -> None:
        self._biz_rules = BusinessRuleValidator()

    def validate(self, document_type: str, data: dict[str, Any]) -> ValidationResult:
        result = ValidationResult()
        schema_cls = SCHEMA_MAP.get(document_type)

        if schema_cls:
            try:
                schema_cls.model_validate(data)
            except PydanticValidationError as e:
                result.add_pydantic_errors(e.errors())

        violations = self._biz_rules.validate(document_type, data)
        result.add_violations(violations)
        return result
