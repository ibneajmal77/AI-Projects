from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from fraud_detection.alerting import build_alert_channels
from fraud_detection.config import AlertingConfig, DriftDetectionConfig, MonitoringConfig
from fraud_detection.observability import build_monitoring_sinks
from fraud_detection.schemas import FraudDecision


@dataclass
class MonitoringManager:
    config: MonitoringConfig
    drift_config: DriftDetectionConfig
    alerting: AlertingConfig
    decisions: list[FraudDecision] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.sinks = build_monitoring_sinks(self.config)
        self.channels = build_alert_channels(self.alerting)

    def record_prediction(self, decision: FraudDecision) -> None:
        self.decisions.append(decision)
        for sink in self.sinks:
            sink.record_prediction(decision)
        self._check_latency(decision)

    def build_drift_report(self) -> str:
        sink_reports = [
            sink.report_drift(self.decisions, self.drift_config)
            for sink in self.sinks
        ]
        report = " | ".join(sink_reports) if sink_reports else "no-monitoring-sinks-enabled"
        Path("artifacts").mkdir(exist_ok=True)
        Path("artifacts/drift_report.txt").write_text(report, encoding="utf-8")
        return report

    def _check_latency(self, decision: FraudDecision) -> None:
        if decision.latency_ms <= 100:
            return
        alert_text = (
            f"High scoring latency for transaction {decision.transaction_id}: "
            f"{decision.latency_ms:.2f}ms."
        )
        for channel in self.channels:
            channel.notify(alert_text)
