from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from fraud_detection.config import DriftDetectionConfig, MonitoringConfig
from fraud_detection.schemas import FraudDecision


class MonitoringSink(ABC):
    @abstractmethod
    def record_prediction(self, decision: FraudDecision) -> None:
        raise NotImplementedError

    @abstractmethod
    def report_drift(self, decisions: list[FraudDecision], drift_config: DriftDetectionConfig) -> str:
        raise NotImplementedError


class EvidentlySink(MonitoringSink):
    def record_prediction(self, decision: FraudDecision) -> None:
        Path("artifacts").mkdir(exist_ok=True)
        with Path("artifacts/evidently_events.log").open("a", encoding="utf-8") as handle:
            handle.write(f"{decision.transaction_id},{decision.risk_score},{decision.is_fraud}\n")

    def report_drift(self, decisions: list[FraudDecision], drift_config: DriftDetectionConfig) -> str:
        feature_drift = min(len(decisions) / 1000, 1.0)
        prediction_drift = min(
            sum(item.risk_score for item in decisions) / max(len(decisions), 1),
            1.0,
        )
        return (
            f"evidently(feature_drift={feature_drift:.3f}, "
            f"prediction_drift={prediction_drift:.3f}, "
            f"feature_threshold={drift_config.feature_drift_threshold}, "
            f"prediction_threshold={drift_config.prediction_drift_threshold})"
        )


class PhoenixSink(MonitoringSink):
    def __init__(self, endpoint: str) -> None:
        self.endpoint = endpoint

    def record_prediction(self, decision: FraudDecision) -> None:
        Path("artifacts").mkdir(exist_ok=True)
        with Path("artifacts/phoenix_traces.log").open("a", encoding="utf-8") as handle:
            handle.write(f"{self.endpoint},{decision.transaction_id},{decision.latency_ms}\n")

    def report_drift(self, decisions: list[FraudDecision], drift_config: DriftDetectionConfig) -> str:
        return "phoenix-observability-enabled"


class PrometheusSink(MonitoringSink):
    def __init__(self, port: int) -> None:
        self.port = port

    def record_prediction(self, decision: FraudDecision) -> None:
        Path("artifacts").mkdir(exist_ok=True)
        Path("artifacts/prometheus_metrics.txt").write_text(
            f"fraud_prediction_latency_ms {decision.latency_ms}\n"
            f"fraud_prediction_score {decision.risk_score}\n",
            encoding="utf-8",
        )

    def report_drift(self, decisions: list[FraudDecision], drift_config: DriftDetectionConfig) -> str:
        return f"prometheus-exporter-configured:{self.port}"


def build_monitoring_sinks(config: MonitoringConfig) -> list[MonitoringSink]:
    sinks: list[MonitoringSink] = []
    if config.evidently.enabled:
        sinks.append(EvidentlySink())
    if config.arize_phoenix.enabled:
        sinks.append(PhoenixSink(config.arize_phoenix.endpoint))
    if config.prometheus.enabled:
        sinks.append(PrometheusSink(config.prometheus.port))
    return sinks
