from __future__ import annotations

from fraud_detection.config import PlatformConfig


def supported_tools() -> dict[str, list[str]]:
    """
    Central provider catalog.
    This is the source of truth for every tool family represented in the project.
    """

    return {
        "data_ingestion": ["kafka", "kinesis", "event_hub"],
        "real_time_features": ["redis"],
        "historical_features": ["feast", "snowflake", "postgres"],
        "feature_engineering_batch": ["pandas", "pyspark"],
        "feature_engineering_stream": ["flink", "pandas"],
        "modeling_primary": ["xgboost", "lightgbm"],
        "modeling_secondary": ["isolation_forest"],
        "modeling_deep": ["autoencoder"],
        "training_platform": ["sagemaker", "vertex_ai", "databricks", "azureml"],
        "experiment_tracking": ["mlflow", "wandb"],
        "model_registry": ["mlflow", "sagemaker"],
        "serving": ["fastapi", "grpc"],
        "explainability": ["shap"],
        "monitoring": ["evidently", "arize_phoenix", "prometheus", "grafana"],
        "drift_detection": ["evidently"],
        "orchestration": ["airflow", "kubeflow"],
        "ci_cd": ["github_actions", "argocd"],
        "infrastructure": ["docker", "kubernetes", "terraform"],
        "alerting": ["pagerduty", "opsgenie", "slack"],
    }


def active_tools(config: PlatformConfig) -> dict[str, str | bool]:
    """
    Resolved provider selection from the current config.
    This is the quickest way to inspect what the platform will actually use.
    """

    return {
        "data_ingestion": config.ingestion.provider,
        "real_time_features": config.online_store.provider,
        "historical_features": config.historical_store.primary_provider,
        "feature_engineering_batch": config.feature_engineering.batch_provider,
        "feature_engineering_stream": config.feature_engineering.stream_provider,
        "modeling_primary": config.modeling.primary_model,
        "modeling_secondary": config.modeling.secondary_model,
        "modeling_deep": config.modeling.deep_model,
        "training_platform": config.training_platform.provider,
        "experiment_tracking": config.experiment_tracking.provider,
        "model_registry": config.model_registry.provider,
        "serving_http": "fastapi",
        "serving_grpc_enabled": config.serving.grpc_enabled,
        "explainability": config.explainability.provider,
        "explainability_enabled": config.explainability.enabled,
        "monitoring_evidently": config.monitoring.evidently.enabled,
        "monitoring_phoenix": config.monitoring.arize_phoenix.enabled,
        "monitoring_prometheus": config.monitoring.prometheus.enabled,
        "monitoring_grafana": config.monitoring.grafana.dashboard_uid,
        "drift_detection": config.drift_detection.provider,
        "orchestration_scheduler": config.orchestration.scheduler,
        "orchestration_kubeflow_pipeline": config.orchestration.kubeflow.pipeline_name,
        "ci": config.ci_cd.ci_provider,
        "cd": config.ci_cd.cd_provider,
        "container_runtime": config.infrastructure.container_runtime,
        "orchestrator": config.infrastructure.orchestrator,
        "provisioner": config.infrastructure.provisioner,
        "alerting_pagerduty": bool(config.alerting.pagerduty.routing_key),
        "alerting_opsgenie": bool(config.alerting.opsgenie.api_key),
        "alerting_slack": bool(config.alerting.slack.webhook_url),
    }
