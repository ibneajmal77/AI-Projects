# Real-Time Fraud Detection: Detailed Architecture Tree

This document is a tree-style breakdown of the full project. It is meant to answer:

- what exists in the system
- which tools are used at each layer
- where configuration selects the active option
- which code file resolves that selection
- what is fully implemented vs fallback vs scaffolded

---

## 1. Complete System Tree

```text
realtime-fraud-detection
|
+-- 1. Client and Transaction Sources
|   |
|   +-- POS terminal
|   +-- ATM
|   +-- branch banking system
|   +-- web checkout
|   +-- mobile app
|   +-- payment gateway / processor / core banking system
|   |
|   +-- Runtime role
|   |   +-- generate transaction authorization events
|   |
|   +-- Main schema
|       +-- src/fraud_detection/schemas.py -> TransactionEvent
|
+-- 2. Data Ingestion Layer
|   |
|   +-- Config section
|   |   +-- configs/platform.example.yaml -> ingestion
|   |   +-- key: ingestion.provider
|   |   +-- options:
|   |       +-- kafka
|   |       +-- kinesis
|   |       +-- event_hub
|   |
|   +-- Config model
|   |   +-- src/fraud_detection/config.py -> IngestionConfig
|   |
|   +-- Runtime resolver
|   |   +-- src/fraud_detection/providers/ingestion.py -> build_ingestion_provider()
|   |
|   +-- Providers
|   |   +-- KafkaIngestionProvider
|   |   |   +-- tool: Apache Kafka
|   |   |   +-- config path:
|   |   |   |   +-- ingestion.kafka.bootstrap_servers
|   |   |   |   +-- ingestion.kafka.topic
|   |   |   |   +-- ingestion.kafka.consumer_group
|   |   |   +-- runtime behavior:
|   |   |       +-- tries real KafkaProducer / KafkaConsumer
|   |   |       +-- falls back to in-memory buffer
|   |   |
|   |   +-- KinesisIngestionProvider
|   |   |   +-- tool: AWS Kinesis
|   |   |   +-- config path:
|   |   |   |   +-- ingestion.kinesis.stream_name
|   |   |   |   +-- ingestion.kinesis.region_name
|   |   |   +-- runtime behavior:
|   |   |       +-- tries boto3 kinesis client
|   |   |       +-- falls back to in-memory buffer
|   |   |
|   |   +-- EventHubIngestionProvider
|   |       +-- tool: Azure Event Hub
|   |       +-- config path:
|   |       |   +-- ingestion.event_hub.connection_str
|   |       |   +-- ingestion.event_hub.eventhub_name
|   |       +-- runtime behavior:
|   |           +-- tries real Event Hub producer
|   |           +-- consume path still mostly local fallback
|   |
|   +-- Main consumer entrypoint
|       +-- src/fraud_detection/consumer.py
|
+-- 3. Online Feature Store
|   |
|   +-- Config section
|   |   +-- configs/platform.example.yaml -> online_store
|   |   +-- key: online_store.provider
|   |   +-- current option:
|   |       +-- redis
|   |
|   +-- Config model
|   |   +-- src/fraud_detection/config.py -> OnlineStoreConfig, RedisConfig
|   |
|   +-- Runtime resolver
|   |   +-- src/fraud_detection/providers/stores.py -> build_online_store()
|   |
|   +-- Provider
|   |   +-- RedisOnlineFeatureStore
|   |       +-- tool: Redis
|   |       +-- config path:
|   |       |   +-- online_store.redis.host
|   |       |   +-- online_store.redis.port
|   |       |   +-- online_store.redis.db
|   |       |   +-- online_store.redis.ttl_seconds
|   |       +-- runtime behavior:
|   |           +-- tries real Redis client and ping
|   |           +-- stores transaction JSON in sorted sets
|   |           +-- computes velocity windows from sorted set timestamps
|   |           +-- falls back to in-memory events_by_customer
|   |
|   +-- Features produced
|       +-- txn_count_1m
|       +-- txn_count_5m
|       +-- txn_count_60m
|       +-- amount_sum_1m
|       +-- amount_sum_5m
|       +-- amount_sum_60m
|
+-- 4. Historical Feature Layer
|   |
|   +-- Config section
|   |   +-- configs/platform.example.yaml -> historical_store
|   |   +-- key: historical_store.primary_provider
|   |   +-- options:
|   |       +-- feast
|   |       +-- snowflake
|   |       +-- postgres
|   |
|   +-- Config model
|   |   +-- src/fraud_detection/config.py -> HistoricalStoreConfig
|   |
|   +-- Runtime resolver
|   |   +-- src/fraud_detection/providers/stores.py -> build_historical_store()
|   |
|   +-- Providers
|   |   +-- FeastHistoricalStore
|   |   |   +-- tool: Feast Feature Store
|   |   |   +-- current implementation:
|   |   |       +-- reads local offline CSV
|   |   |       +-- file: infra/feast/data/customer_features.csv
|   |   |   +-- config path:
|   |   |       +-- historical_store.feast.repo_path
|   |   |       +-- historical_store.feast.feature_service_name
|   |   |
|   |   +-- SnowflakeHistoricalStore
|   |   |   +-- tool: Snowflake
|   |   |   +-- current implementation:
|   |   |       +-- attempts SQL query on customer_features table
|   |   |       +-- falls back to deterministic defaults
|   |   |   +-- config path:
|   |   |       +-- historical_store.snowflake.account
|   |   |       +-- historical_store.snowflake.user
|   |   |       +-- historical_store.snowflake.password
|   |   |       +-- historical_store.snowflake.warehouse
|   |   |       +-- historical_store.snowflake.database
|   |   |       +-- historical_store.snowflake.schema
|   |   |
|   |   +-- PostgresHistoricalStore
|   |       +-- tool: PostgreSQL
|   |       +-- current implementation:
|   |           +-- attempts SQL query on customer_features table
|   |           +-- falls back to deterministic defaults
|   |       +-- config path:
|   |           +-- historical_store.postgres.dsn
|   |
|   +-- Historical features returned
|       +-- avg_amount_30d
|       +-- std_amount_30d
|       +-- txn_count_30d
|       +-- chargeback_ratio_90d
|       +-- card_age_days
|       +-- amount_velocity_ratio_30d
|
+-- 5. Feature Engineering Layer
|   |
|   +-- Transaction + feature join
|   |   +-- src/fraud_detection/features.py -> build_feature_vector()
|   |
|   +-- Config section
|   |   +-- configs/platform.example.yaml -> feature_engineering
|   |   +-- key: feature_engineering.batch_provider
|   |   +-- options:
|   |   |   +-- pandas
|   |   |   +-- pyspark
|   |   +-- key: feature_engineering.stream_provider
|   |   +-- options:
|   |       +-- flink
|   |       +-- pandas
|   |
|   +-- Config model
|   |   +-- src/fraud_detection/config.py -> FeatureEngineeringConfig
|   |
|   +-- Runtime resolvers
|   |   +-- src/fraud_detection/feature_engines.py -> build_batch_feature_engine()
|   |   +-- src/fraud_detection/feature_engines.py -> build_stream_feature_engine()
|   |
|   +-- Batch providers
|   |   +-- PandasBatchFeatureEngine
|   |   |   +-- tool: pandas
|   |   |   +-- produces:
|   |   |       +-- amount_velocity_ratio
|   |   |       +-- amount_velocity_ratio_30d
|   |   |
|   |   +-- PySparkBatchFeatureEngine
|   |       +-- tool: PySpark
|   |       +-- current implementation:
|   |           +-- contract-compatible local logic
|   |           +-- not a real Spark job yet
|   |
|   +-- Stream providers
|       +-- FlinkStreamFeatureEngine
|       |   +-- tool: Flink
|       |   +-- current implementation:
|       |       +-- descriptive pipeline contract
|       |       +-- not a deployed Flink job yet
|       |
|       +-- PandasStreamFeatureEngine
|           +-- tool: pandas
|           +-- local in-process dev/test behavior
|
+-- 6. Modeling Layer
|   |
|   +-- Config section
|   |   +-- configs/platform.example.yaml -> modeling
|   |   +-- key: modeling.primary_model
|   |   +-- options:
|   |   |   +-- lightgbm
|   |   |   +-- xgboost
|   |   +-- key: modeling.secondary_model
|   |   +-- option:
|   |   |   +-- isolation_forest
|   |   +-- key: modeling.deep_model
|   |   +-- option:
|   |   |   +-- autoencoder
|   |   +-- key: modeling.risk_threshold
|   |   +-- key: modeling.artifact_dir
|   |
|   +-- Config model
|   |   +-- src/fraud_detection/config.py -> ModelingConfig
|   |
|   +-- Runtime code
|   |   +-- src/fraud_detection/modeling.py
|   |   +-- train_models()
|   |   +-- score_features()
|   |   +-- FraudModelBundle
|   |
|   +-- Models
|   |   +-- primary supervised model
|   |   |   +-- LightGBM
|   |   |   +-- XGBoost
|   |   |   +-- fallback:
|   |   |       +-- LogisticRegression if boost libs unavailable
|   |   |
|   |   +-- anomaly model
|   |   |   +-- IsolationForest
|   |   |
|   |   +-- deep / rare-pattern model
|   |       +-- Autoencoder contract
|   |       +-- current state:
|   |           +-- threshold-based placeholder
|   |           +-- full PyTorch model not yet implemented
|   |
|   +-- Inference output
|       +-- primary_probability
|       +-- anomaly_risk
|       +-- autoencoder_risk
|       +-- ensemble_score
|
+-- 7. Explainability Layer
|   |
|   +-- Config section
|   |   +-- configs/platform.example.yaml -> explainability
|   |   +-- key: explainability.provider
|   |   +-- options:
|   |   |   +-- shap
|   |   +-- key: explainability.enabled
|   |   +-- key: explainability.top_k_features
|   |
|   +-- Config model
|   |   +-- src/fraud_detection/config.py -> ExplainabilityConfig
|   |
|   +-- Runtime resolver
|   |   +-- src/fraud_detection/explainability.py -> build_explainability_provider()
|   |
|   +-- Provider
|   |   +-- ShapExplainabilityProvider
|   |       +-- tool: SHAP
|   |       +-- runtime behavior:
|   |           +-- tries real shap.Explainer(...)
|   |           +-- falls back to deterministic explanation scores
|   |
|   +-- Used in
|       +-- src/fraud_detection/scoring.py
|
+-- 8. Real-Time Scoring Service
|   |
|   +-- Main runtime
|   |   +-- src/fraud_detection/scoring.py -> FraudScoringService
|   |
|   +-- Responsibilities
|   |   +-- record transaction in online store
|   |   +-- fetch online features
|   |   +-- fetch historical features
|   |   +-- build feature vector
|   |   +-- score model ensemble
|   |   +-- generate explainability output
|   |   +-- record monitoring data
|   |   +-- return FraudDecision
|   |
|   +-- Decision object
|       +-- src/fraud_detection/schemas.py -> FraudDecision
|
+-- 9. Serving Layer
|   |
|   +-- HTTP API
|   |   +-- tool: FastAPI
|   |   +-- file: src/fraud_detection/api.py
|   |   +-- startup lifecycle:
|   |       +-- loads config
|   |       +-- creates FraudScoringService
|   |       +-- creates serving adapters
|   |
|   +-- Config section
|   |   +-- configs/platform.example.yaml -> serving
|   |   +-- keys:
|   |       +-- serving.api_host
|   |       +-- serving.api_port
|   |       +-- serving.grpc_enabled
|   |       +-- serving.max_latency_ms
|   |
|   +-- Config model
|   |   +-- src/fraud_detection/config.py -> ServingConfig
|   |
|   +-- Runtime resolver
|   |   +-- src/fraud_detection/serving.py -> build_serving_adapters()
|   |
|   +-- Serving adapters
|   |   +-- FastAPIServingAdapter
|   |   |   +-- tool: FastAPI
|   |   |
|   |   +-- GrpcServingAdapter
|   |       +-- tool: gRPC
|   |       +-- current state:
|   |           +-- configuration contract only
|   |           +-- full gRPC server/client not implemented
|   |
|   +-- API endpoints
|       +-- GET /health
|       +-- GET /config
|       +-- GET /tools
|       +-- GET /serving
|       +-- POST /score
|       +-- GET /drift
|
+-- 10. Monitoring and Drift Layer
|   |
|   +-- Config section
|   |   +-- configs/platform.example.yaml -> monitoring
|   |   +-- configs/platform.example.yaml -> drift_detection
|   |   +-- keys:
|   |       +-- monitoring.evidently.enabled
|   |       +-- monitoring.arize_phoenix.enabled
|   |       +-- monitoring.arize_phoenix.endpoint
|   |       +-- monitoring.prometheus.enabled
|   |       +-- monitoring.prometheus.port
|   |       +-- monitoring.grafana.dashboard_uid
|   |       +-- drift_detection.provider
|   |       +-- drift_detection.feature_drift_threshold
|   |       +-- drift_detection.prediction_drift_threshold
|   |
|   +-- Config model
|   |   +-- src/fraud_detection/config.py -> MonitoringConfig, DriftDetectionConfig
|   |
|   +-- Runtime resolvers
|   |   +-- src/fraud_detection/observability.py -> build_monitoring_sinks()
|   |   +-- src/fraud_detection/monitoring.py -> MonitoringManager
|   |
|   +-- Monitoring sinks
|   |   +-- EvidentlySink
|   |   |   +-- tool: Evidently AI
|   |   |   +-- current state:
|   |   |       +-- simplified report/log flow
|   |   |       +-- not full native Evidently reporting
|   |   |
|   |   +-- PhoenixSink
|   |   |   +-- tool: Arize Phoenix
|   |   |   +-- current state:
|   |   |       +-- simplified trace log flow
|   |   |       +-- not full native Phoenix integration
|   |   |
|   |   +-- PrometheusSink
|   |       +-- tool: Prometheus
|   |       +-- current state:
|   |           +-- file-based metrics artifact
|   |           +-- not full exporter endpoint yet
|   |
|   +-- Dashboard layer
|       +-- tool: Grafana
|       +-- current state:
|           +-- config/documentation only
|           +-- not provisioned automatically
|
+-- 11. Alerting Layer
|   |
|   +-- Config section
|   |   +-- configs/platform.example.yaml -> alerting
|   |   +-- keys:
|   |       +-- alerting.pagerduty.routing_key
|   |       +-- alerting.opsgenie.api_key
|   |       +-- alerting.slack.webhook_url
|   |
|   +-- Config model
|   |   +-- src/fraud_detection/config.py -> AlertingConfig
|   |
|   +-- Runtime resolver
|   |   +-- src/fraud_detection/alerting.py -> build_alert_channels()
|   |
|   +-- Channels
|   |   +-- PagerDutyChannel
|   |   |   +-- tool: PagerDuty
|   |   |   +-- tries outbound HTTP event
|   |   |   +-- also writes local alert artifact
|   |   |
|   |   +-- OpsGenieChannel
|   |   |   +-- tool: OpsGenie
|   |   |   +-- tries outbound HTTP event
|   |   |   +-- also writes local alert artifact
|   |   |
|   |   +-- SlackChannel
|   |       +-- tool: Slack
|   |       +-- tries outbound webhook
|   |       +-- also writes local alert artifact
|   |
|   +-- Trigger point
|       +-- high-latency breach in src/fraud_detection/monitoring.py
|
+-- 12. Training and Retraining Layer
|   |
|   +-- Pipeline entrypoint
|   |   +-- src/fraud_detection/pipeline.py -> train_and_register()
|   |
|   +-- Synthetic training data
|   |   +-- src/fraud_detection/training/data_factory.py
|   |
|   +-- Config section
|   |   +-- configs/platform.example.yaml -> training_platform
|   |   +-- key: training_platform.provider
|   |   +-- options:
|   |       +-- sagemaker
|   |       +-- vertex_ai
|   |       +-- databricks
|   |       +-- azureml
|   |
|   +-- Config model
|   |   +-- src/fraud_detection/config.py -> TrainingPlatformConfig
|   |
|   +-- Runtime resolver
|   |   +-- src/fraud_detection/training/platforms.py -> build_training_platform()
|   |
|   +-- Providers
|   |   +-- SageMakerTrainingPlatform
|   |   +-- VertexAITrainingPlatform
|   |   +-- DatabricksTrainingPlatform
|   |   +-- AzureMLTrainingPlatform
|   |
|   +-- Current state
|       +-- provider contracts return symbolic job URIs
|       +-- local training still happens in-repo
|       +-- real managed job submission not yet implemented
|
+-- 13. Experiment Tracking Layer
|   |
|   +-- Config section
|   |   +-- configs/platform.example.yaml -> experiment_tracking
|   |   +-- key: experiment_tracking.provider
|   |   +-- options:
|   |       +-- mlflow
|   |       +-- wandb
|   |
|   +-- Config model
|   |   +-- src/fraud_detection/config.py -> ExperimentTrackingConfig
|   |
|   +-- Runtime resolver
|   |   +-- src/fraud_detection/tracking.py -> build_experiment_tracker()
|   |
|   +-- Providers
|   |   +-- MLflowTracker
|   |   |   +-- tool: MLflow
|   |   |   +-- config path:
|   |   |       +-- experiment_tracking.mlflow.tracking_uri
|   |   |       +-- experiment_tracking.mlflow.experiment_name
|   |   |   +-- runtime behavior:
|   |   |       +-- tries real mlflow logging
|   |   |       +-- falls back to artifacts/mlflow_run.txt
|   |   |
|   |   +-- WandbTracker
|   |       +-- tool: Weights & Biases
|   |       +-- config path:
|   |           +-- experiment_tracking.wandb.project
|   |           +-- experiment_tracking.wandb.entity
|   |       +-- runtime behavior:
|   |           +-- tries real wandb run/log
|   |           +-- falls back to artifacts/wandb_run.txt
|
+-- 14. Model Registry Layer
|   |
|   +-- Config section
|   |   +-- configs/platform.example.yaml -> model_registry
|   |   +-- key: model_registry.provider
|   |   +-- options:
|   |       +-- mlflow
|   |       +-- sagemaker
|   |
|   +-- Config model
|   |   +-- src/fraud_detection/config.py -> ModelRegistryConfig
|   |
|   +-- Runtime resolver
|   |   +-- src/fraud_detection/tracking.py -> build_model_registry()
|   |
|   +-- Providers
|   |   +-- MLflowModelRegistry
|   |   |   +-- tool: MLflow Registry
|   |   |   +-- current behavior:
|   |   |       +-- tries real model registration
|   |   |       +-- falls back to symbolic URI
|   |   |
|   |   +-- SageMakerModelRegistry
|   |       +-- tool: SageMaker Model Registry
|   |       +-- current behavior:
|   |           +-- symbolic URI contract only
|
+-- 15. Orchestration Layer
|   |
|   +-- Config section
|   |   +-- configs/platform.example.yaml -> orchestration
|   |   +-- key: orchestration.scheduler
|   |   +-- options:
|   |       +-- airflow
|   |       +-- kubeflow
|   |
|   +-- Config model
|   |   +-- src/fraud_detection/config.py -> OrchestrationConfig
|   |
|   +-- Artifacts
|   |   +-- dags/retraining_dag.py
|   |   |   +-- tool: Apache Airflow
|   |   |
|   |   +-- kubeflow/pipeline.py
|   |       +-- tool: Kubeflow Pipelines
|   |
|   +-- Current state
|       +-- Airflow DAG scaffold exists
|       +-- Kubeflow pipeline contract exists
|       +-- runtime switching not fully wired for remote orchestrators
|
+-- 16. CI/CD Layer
|   |
|   +-- Config section
|   |   +-- configs/platform.example.yaml -> ci_cd
|   |   +-- keys:
|   |       +-- ci_cd.ci_provider
|   |       +-- ci_cd.cd_provider
|   |
|   +-- Config model
|   |   +-- src/fraud_detection/config.py -> CiCdConfig
|   |
|   +-- Artifacts
|   |   +-- .github/workflows/ci.yml
|   |   |   +-- tool: GitHub Actions
|   |   |
|   |   +-- argocd/application.yaml
|   |       +-- tool: ArgoCD
|   |
|   +-- Current state
|       +-- artifact-level support
|       +-- not dynamically switched at runtime
|
+-- 17. Infrastructure Layer
|   |
|   +-- Config section
|   |   +-- configs/platform.example.yaml -> infrastructure
|   |   +-- keys:
|   |       +-- infrastructure.container_runtime
|   |       +-- infrastructure.orchestrator
|   |       +-- infrastructure.provisioner
|   |
|   +-- Config model
|   |   +-- src/fraud_detection/config.py -> InfrastructureConfig
|   |
|   +-- Artifacts
|   |   +-- infra/docker/Dockerfile
|   |   |   +-- tool: Docker
|   |   |
|   |   +-- infra/kubernetes/deployment.yaml
|   |   +-- infra/kubernetes/service.yaml
|   |   |   +-- tool: Kubernetes
|   |   |
|   |   +-- infra/terraform/main.tf
|   |       +-- tool: Terraform
|   |
|   +-- Current state
|       +-- deployment/provisioning scaffold
|       +-- not full validated production environment
|
+-- 18. Tool Discovery and Introspection
|   |
|   +-- Runtime catalog
|   |   +-- src/fraud_detection/tool_catalog.py
|   |   +-- supported_tools()
|   |   +-- active_tools()
|   |
|   +-- API visibility
|   |   +-- GET /config
|   |   +-- GET /tools
|   |   +-- GET /serving
|   |
|   +-- Purpose
|       +-- decode which providers exist
|       +-- decode which providers are active
|       +-- inspect resolved config choices
|
+-- 19. Documentation Layer
    |
    +-- docs/architecture.md
    +-- docs/architecture-diagram.md
    +-- docs/architecture-visual.md
    +-- docs/architecture-visual.svg
    +-- docs/architecture-tree.md
    +-- docs/configuration-reference.md
    +-- docs/implementation-gap-analysis.md
```

---

## 2. Config Selection Map

```text
configs/platform.example.yaml
|
+-- ingestion.provider ----------------------------> build_ingestion_provider()
|   +-- kafka ------------------------------------> KafkaIngestionProvider
|   +-- kinesis ----------------------------------> KinesisIngestionProvider
|   +-- event_hub --------------------------------> EventHubIngestionProvider
|
+-- online_store.provider -------------------------> build_online_store()
|   +-- redis ------------------------------------> RedisOnlineFeatureStore
|
+-- historical_store.primary_provider ------------> build_historical_store()
|   +-- feast ------------------------------------> FeastHistoricalStore
|   +-- snowflake --------------------------------> SnowflakeHistoricalStore
|   +-- postgres ---------------------------------> PostgresHistoricalStore
|
+-- feature_engineering.batch_provider -----------> build_batch_feature_engine()
|   +-- pandas -----------------------------------> PandasBatchFeatureEngine
|   +-- pyspark ----------------------------------> PySparkBatchFeatureEngine
|
+-- feature_engineering.stream_provider ----------> build_stream_feature_engine()
|   +-- flink ------------------------------------> FlinkStreamFeatureEngine
|   +-- pandas -----------------------------------> PandasStreamFeatureEngine
|
+-- modeling.primary_model -----------------------> train_models()
|   +-- lightgbm ---------------------------------> LGBMClassifier
|   +-- xgboost ----------------------------------> XGBClassifier
|
+-- explainability.provider ----------------------> build_explainability_provider()
|   +-- shap -------------------------------------> ShapExplainabilityProvider
|
+-- training_platform.provider -------------------> build_training_platform()
|   +-- sagemaker --------------------------------> SageMakerTrainingPlatform
|   +-- vertex_ai --------------------------------> VertexAITrainingPlatform
|   +-- databricks -------------------------------> DatabricksTrainingPlatform
|   +-- azureml ----------------------------------> AzureMLTrainingPlatform
|
+-- experiment_tracking.provider -----------------> build_experiment_tracker()
|   +-- mlflow -----------------------------------> MLflowTracker
|   +-- wandb ------------------------------------> WandbTracker
|
+-- model_registry.provider ----------------------> build_model_registry()
|   +-- mlflow -----------------------------------> MLflowModelRegistry
|   +-- sagemaker --------------------------------> SageMakerModelRegistry
|
+-- monitoring.*.enabled -------------------------> build_monitoring_sinks()
|   +-- evidently.enabled ------------------------> EvidentlySink
|   +-- arize_phoenix.enabled --------------------> PhoenixSink
|   +-- prometheus.enabled -----------------------> PrometheusSink
|
+-- alerting credentials present -----------------> build_alert_channels()
|   +-- pagerduty.routing_key --------------------> PagerDutyChannel
|   +-- opsgenie.api_key -------------------------> OpsGenieChannel
|   +-- slack.webhook_url ------------------------> SlackChannel
|
+-- serving.grpc_enabled -------------------------> build_serving_adapters()
    +-- false / true -----------------------------> GrpcServingAdapter metadata
```

---

## 3. Runtime File Ownership Map

```text
src/fraud_detection/
|
+-- config.py
|   +-- all typed configuration models
|   +-- load_config()
|
+-- api.py
|   +-- FastAPI app
|   +-- startup lifecycle
|   +-- /config, /tools, /serving, /score, /drift
|
+-- scoring.py
|   +-- FraudScoringService
|   +-- online path orchestration
|
+-- features.py
|   +-- feature vector construction
|
+-- feature_engines.py
|   +-- pandas / pyspark / flink / pandas-stream engine factories
|
+-- explainability.py
|   +-- SHAP-capable explanation provider
|
+-- modeling.py
|   +-- model training
|   +-- model bundle save/load
|   +-- scoring logic
|
+-- pipeline.py
|   +-- train and register flow
|
+-- tracking.py
|   +-- MLflow / W&B tracking
|   +-- MLflow / SageMaker registry
|
+-- monitoring.py
|   +-- monitoring manager
|   +-- latency-triggered alerts
|
+-- observability.py
|   +-- Evidently / Phoenix / Prometheus sink builders
|
+-- alerting.py
|   +-- PagerDuty / OpsGenie / Slack channels
|
+-- serving.py
|   +-- HTTP + gRPC serving adapter metadata
|
+-- providers/ingestion.py
|   +-- Kafka / Kinesis / Event Hub providers
|
+-- providers/stores.py
    +-- Redis online store
    +-- Feast / Snowflake / Postgres historical stores
```

---

## 4. Current Status by Layer

```text
Fully implemented in repo
|
+-- FastAPI scoring API
+-- config-driven provider selection
+-- Redis online store with fallback
+-- Feast-style local historical dataset
+-- PostgreSQL historical query path
+-- Snowflake historical query path
+-- Kafka path
+-- Kinesis path
+-- SHAP-capable explainability with fallback
+-- MLflow tracking path
+-- W&B tracking path
+-- alert channel HTTP delivery attempts

Partially implemented
|
+-- Azure Event Hub consume path
+-- Prometheus integration
+-- Evidently integration
+-- Phoenix integration
+-- MLflow registry config alignment

Scaffold / contract only
|
+-- full PyTorch autoencoder
+-- real gRPC server/client
+-- real Flink deployed job
+-- real PySpark backend job execution
+-- managed SageMaker training job
+-- managed Vertex AI training job
+-- managed Databricks training job
+-- managed AzureML training job
+-- SageMaker registry integration
+-- full Grafana provisioning
+-- full production Terraform/Kubernetes/ArgoCD environment
```

---

## 5. Best Reading Order

If you want to understand the whole project quickly, read in this order:

1. [architecture-visual.md](/D:/Projects/Project1/docs/architecture-visual.md)
2. [architecture.md](/D:/Projects/Project1/docs/architecture.md)
3. [architecture-tree.md](/D:/Projects/Project1/docs/architecture-tree.md)
4. [configuration-reference.md](/D:/Projects/Project1/docs/configuration-reference.md)
5. [implementation-gap-analysis.md](/D:/Projects/Project1/docs/implementation-gap-analysis.md)
