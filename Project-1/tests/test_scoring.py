from fraud_detection.config import load_config
from fraud_detection.schemas import TransactionEvent
from fraud_detection.scoring import FraudScoringService


def test_score_transaction() -> None:
    service = FraudScoringService(load_config("configs/platform.example.yaml"))
    result = service.score_transaction(
        TransactionEvent(
            transaction_id="txn-test-001",
            customer_id="cust-test-001",
            merchant_id="merchant-001",
            card_token="card-001",
            amount=199.99,
            country="US",
            channel="ecommerce",
            merchant_category="retail",
            device_id="device-001",
            ip_address="198.51.100.1",
        )
    )
    assert result.transaction_id == "txn-test-001"
    assert 0.0 <= result.risk_score <= 1.0
