from __future__ import annotations

from time import perf_counter

from fraud_detection.config import PlatformConfig
from fraud_detection.explainability import build_explainability_provider
from fraud_detection.feature_engines import build_stream_feature_engine
from fraud_detection.features import build_feature_vector
from fraud_detection.modeling import score_features
from fraud_detection.monitoring import MonitoringManager
from fraud_detection.pipeline import load_or_train_bundle
from fraud_detection.providers.stores import build_historical_store, build_online_store
from fraud_detection.schemas import FraudDecision, TransactionEvent


class FraudScoringService:
    def __init__(self, config: PlatformConfig) -> None:
        self.config = config
        self.online_store = build_online_store(config.online_store)
        self.historical_store = build_historical_store(config.historical_store)
        self.model_bundle = load_or_train_bundle(config)
        self.explainability = build_explainability_provider(config.explainability)
        self.stream_engine = build_stream_feature_engine(config.feature_engineering)
        self.monitoring = MonitoringManager(
            config.monitoring,
            config.drift_detection,
            config.alerting,
        )

    def score_transaction(self, event: TransactionEvent) -> FraudDecision:
        start = perf_counter()

        self.online_store.record_transaction(event)
        online_features = self.online_store.get_velocity_features(event.customer_id)
        historical_features = self.historical_store.get_customer_features(event.customer_id)
        feature_vector = build_feature_vector(event, online_features, historical_features)

        risk_score, explanations = score_features(self.model_bundle, feature_vector.values)
        explanations = self.explainability.explain(
            feature_vector.values,
            explanations,
            model=self.model_bundle.primary_model,
            feature_names=self.model_bundle.feature_names,
        )
        latency_ms = (perf_counter() - start) * 1000
        is_fraud = risk_score >= self.config.modeling.risk_threshold
        decision = FraudDecision(
            transaction_id=event.transaction_id,
            risk_score=round(risk_score, 4),
            is_fraud=is_fraud,
            decision="decline" if is_fraud else "approve",
            explanations=explanations,
            latency_ms=round(latency_ms, 3),
            model_version=self.model_bundle.version,
            metadata={
                "max_latency_ms": self.config.serving.max_latency_ms,
                "provider_stack": {
                    "ingestion": self.config.ingestion.provider,
                    "online_store": self.config.online_store.provider,
                    "historical_store": self.config.historical_store.primary_provider,
                    "training_platform": self.config.training_platform.provider,
                    "experiment_tracking": self.config.experiment_tracking.provider,
                    "model_registry": self.config.model_registry.provider,
                    "stream_feature_engine": self.stream_engine.describe_pipeline()["engine"],
                    "explainability": self.config.explainability.provider,
                },
            },
        )
        self.monitoring.record_prediction(decision)
        return decision
