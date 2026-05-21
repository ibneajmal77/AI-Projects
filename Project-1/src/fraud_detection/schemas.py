from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field


class TransactionEvent(BaseModel):
    transaction_id: str
    customer_id: str
    merchant_id: str
    card_token: str
    amount: float
    currency: str = "USD"
    country: str
    channel: str
    merchant_category: str
    device_id: str
    ip_address: str
    event_time: datetime = Field(default_factory=lambda: datetime.now(UTC))


class HistoricalFeatureRow(BaseModel):
    customer_id: str
    avg_amount_30d: float
    std_amount_30d: float
    txn_count_30d: int
    chargeback_ratio_90d: float
    card_age_days: int
    amount_velocity_ratio_30d: float = 1.0


class FeatureVector(BaseModel):
    transaction_id: str
    customer_id: str
    values: dict[str, float | int | str]


class FraudDecision(BaseModel):
    transaction_id: str
    risk_score: float
    is_fraud: bool
    decision: str
    explanations: dict[str, float]
    latency_ms: float
    model_version: str
    metadata: dict[str, Any] = Field(default_factory=dict)
