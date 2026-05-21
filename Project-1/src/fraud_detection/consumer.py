from __future__ import annotations

from fraud_detection.config import load_config
from fraud_detection.providers.ingestion import build_ingestion_provider
from fraud_detection.scoring import FraudScoringService
from fraud_detection.schemas import TransactionEvent


def run_stream_processor(config_path: str = "configs/platform.example.yaml") -> list[dict[str, str | float | bool]]:
    config = load_config(config_path)
    ingestion = build_ingestion_provider(config.ingestion)
    scoring_service = FraudScoringService(config)

    # Demo event allows the consumer to run locally without external producers.
    ingestion.publish(
        TransactionEvent(
            transaction_id="txn-demo-001",
            customer_id="cust-001",
            merchant_id="m-123",
            card_token="card-123",
            amount=499.99,
            country="GB",
            channel="ecommerce",
            merchant_category="electronics",
            device_id="device-01",
            ip_address="203.0.113.1",
        )
    )

    results = []
    for event in ingestion.consume():
        decision = scoring_service.score_transaction(event)
        results.append(decision.model_dump())
    return results
