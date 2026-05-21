from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field


class ProjectConfig(BaseModel):
    name: str
    environment: str
    region: str


class KafkaConfig(BaseModel):
    bootstrap_servers: list[str]
    topic: str
    consumer_group: str


class KinesisConfig(BaseModel):
    stream_name: str
    region_name: str


class EventHubConfig(BaseModel):
    connection_str: str
    eventhub_name: str


class IngestionConfig(BaseModel):
    provider: Literal["kafka", "kinesis", "event_hub"]
    kafka: KafkaConfig
    kinesis: KinesisConfig
    event_hub: EventHubConfig


class RedisConfig(BaseModel):
    host: str
    port: int
    db: int
    ttl_seconds: int


class OnlineStoreConfig(BaseModel):
    provider: Literal["redis"]
    redis: RedisConfig


class FeastConfig(BaseModel):
    repo_path: str
    feature_service_name: str


class SnowflakeConfig(BaseModel):
    account: str
    user: str
    password: str
    warehouse: str
    database: str
    schema: str


class PostgresConfig(BaseModel):
    dsn: str


class HistoricalStoreConfig(BaseModel):
    primary_provider: Literal["feast", "snowflake", "postgres"]
    feast: FeastConfig
    snowflake: SnowflakeConfig
    postgres: PostgresConfig


class FeatureEngineeringConfig(BaseModel):
    batch_provider: Literal["pandas", "pyspark"]
    stream_provider: Literal["flink", "pandas"]
    velocity_windows_minutes: list[int] = Field(default_factory=lambda: [1, 5, 60])


class ModelingConfig(BaseModel):
    primary_model: Literal["xgboost", "lightgbm"]
    secondary_model: Literal["isolation_forest"]
    deep_model: Literal["autoencoder"]
    risk_threshold: float
    artifact_dir: str


class SageMakerConfig(BaseModel):
    role_arn: str


class VertexAIConfig(BaseModel):
    project_id: str
    location: str


class DatabricksConfig(BaseModel):
    workspace_url: str


class AzureMLConfig(BaseModel):
    subscription_id: str
    resource_group: str
    workspace_name: str


class TrainingPlatformConfig(BaseModel):
    provider: Literal["sagemaker", "vertex_ai", "databricks", "azureml"]
    sagemaker: SageMakerConfig
    vertex_ai: VertexAIConfig
    databricks: DatabricksConfig
    azureml: AzureMLConfig


class MLflowTrackingConfig(BaseModel):
    tracking_uri: str
    experiment_name: str


class WandbConfig(BaseModel):
    project: str
    entity: str


class ExperimentTrackingConfig(BaseModel):
    provider: Literal["mlflow", "wandb"]
    mlflow: MLflowTrackingConfig
    wandb: WandbConfig


class MLflowRegistryConfig(BaseModel):
    registered_model_name: str


class SageMakerRegistryConfig(BaseModel):
    package_group_name: str


class ModelRegistryConfig(BaseModel):
    provider: Literal["mlflow", "sagemaker"]
    mlflow: MLflowRegistryConfig
    sagemaker: SageMakerRegistryConfig


class ServingConfig(BaseModel):
    api_host: str
    api_port: int
    grpc_enabled: bool
    max_latency_ms: int


class ExplainabilityConfig(BaseModel):
    provider: Literal["shap"]
    enabled: bool
    top_k_features: int = 5


class EvidentlyConfig(BaseModel):
    enabled: bool


class ArizePhoenixConfig(BaseModel):
    enabled: bool
    endpoint: str


class PrometheusConfig(BaseModel):
    enabled: bool
    port: int


class GrafanaConfig(BaseModel):
    dashboard_uid: str


class MonitoringConfig(BaseModel):
    evidently: EvidentlyConfig
    arize_phoenix: ArizePhoenixConfig
    prometheus: PrometheusConfig
    grafana: GrafanaConfig


class DriftDetectionConfig(BaseModel):
    provider: Literal["evidently"]
    feature_drift_threshold: float
    prediction_drift_threshold: float


class KubeflowConfig(BaseModel):
    pipeline_name: str


class OrchestrationConfig(BaseModel):
    scheduler: Literal["airflow", "kubeflow"]
    kubeflow: KubeflowConfig


class CiCdConfig(BaseModel):
    ci_provider: Literal["github_actions"]
    cd_provider: Literal["argocd"]


class InfrastructureConfig(BaseModel):
    container_runtime: Literal["docker"]
    orchestrator: Literal["kubernetes"]
    provisioner: Literal["terraform"]


class PagerDutyConfig(BaseModel):
    routing_key: str


class OpsGenieConfig(BaseModel):
    api_key: str


class SlackConfig(BaseModel):
    webhook_url: str


class AlertingConfig(BaseModel):
    pagerduty: PagerDutyConfig
    opsgenie: OpsGenieConfig
    slack: SlackConfig


class PlatformConfig(BaseModel):
    project: ProjectConfig
    ingestion: IngestionConfig
    online_store: OnlineStoreConfig
    historical_store: HistoricalStoreConfig
    feature_engineering: FeatureEngineeringConfig
    modeling: ModelingConfig
    training_platform: TrainingPlatformConfig
    experiment_tracking: ExperimentTrackingConfig
    model_registry: ModelRegistryConfig
    serving: ServingConfig
    explainability: ExplainabilityConfig
    monitoring: MonitoringConfig
    drift_detection: DriftDetectionConfig
    orchestration: OrchestrationConfig
    ci_cd: CiCdConfig
    infrastructure: InfrastructureConfig
    alerting: AlertingConfig


def load_config(path: str | Path) -> PlatformConfig:
    with Path(path).open("r", encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    return PlatformConfig.model_validate(raw)
