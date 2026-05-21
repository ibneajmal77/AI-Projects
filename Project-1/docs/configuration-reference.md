# Configuration Reference

This project is configuration-driven. The full example is in [configs/platform.example.yaml](/D:/Projects/Project1/configs/platform.example.yaml).

## How to Choose Tools

Set the provider field for each layer. The factories resolve the implementation at runtime.

Examples:

```yaml
ingestion:
  provider: kafka
```

```yaml
historical_store:
  primary_provider: snowflake
```

```yaml
training_platform:
  provider: databricks
```

## Supported Tool Matrix

- Data ingestion: `kafka`, `kinesis`, `event_hub`
- Real-time features: `redis`
- Historical features: `feast`, `snowflake`, `postgres`
- Batch feature engineering: `pandas`, `pyspark`
- Streaming feature engineering: `flink`, `pandas`
- Primary models: `lightgbm`, `xgboost`
- Anomaly model: `isolation_forest`
- Deep model: `autoencoder`
- Training platform: `sagemaker`, `vertex_ai`, `databricks`, `azureml`
- Experiment tracking: `mlflow`, `wandb`
- Model registry: `mlflow`, `sagemaker`
- Serving: `fastapi`, `grpc`
- Explainability: `shap`
- Monitoring: `evidently`, `arize_phoenix`, `prometheus`, `grafana`
- Drift detection: `evidently`
- Orchestration: `airflow`, `kubeflow`
- CI/CD: `github_actions`, `argocd`
- Infrastructure: `docker`, `kubernetes`, `terraform`
- Alerting: `pagerduty`, `opsgenie`, `slack`

## Runtime Introspection

Use the API to inspect the configured stack:

- `GET /config` shows the resolved active provider selections
- `GET /tools` shows both supported and active tool choices
- `GET /serving` shows the resolved serving adapters for HTTP and internal RPC

## Backend Behavior

The project now follows this runtime rule across several layers:

- if a real backend client can be created successfully, the provider uses it
- otherwise the provider falls back to the local reference implementation

This currently applies to:

- Kafka producer and consumer setup
- Kinesis client setup
- Event Hub producer setup
- Redis online feature storage
- Snowflake historical feature queries
- PostgreSQL historical feature queries
- MLflow tracking and registry
- Weights & Biases tracking
- SHAP explainability
- PagerDuty, OpsGenie, and Slack alert delivery

## Local Reference Data

The local Feast-style historical feature source is:

- [customer_features.csv](/D:/Projects/Project1/infra/feast/data/customer_features.csv)

The Feast provider reads this file when `historical_store.primary_provider: feast`.
