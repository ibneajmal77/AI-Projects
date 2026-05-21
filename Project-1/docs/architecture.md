# Real-Time Fraud Detection Architecture

Visual companion:

- [architecture-diagram.md](/D:/Projects/Project1/docs/architecture-diagram.md)
- [architecture-visual.md](/D:/Projects/Project1/docs/architecture-visual.md)
- [architecture-tree.md](/D:/Projects/Project1/docs/architecture-tree.md)
- [architecture-tree-visual.md](/D:/Projects/Project1/docs/architecture-tree-visual.md)
- [architecture-tree-structured.md](/D:/Projects/Project1/docs/architecture-tree-structured.md)

## 1. Objective

This project implements a configuration-driven fraud detection platform designed for low-latency payment risk scoring. The target operating model is the same pattern used by banks, card networks, PSPs, and fintech platforms:

- ingest every transaction event in real time
- compute online velocity features in Redis or the local fallback store
- join with historical features
- score the transaction with a supervised model plus anomaly layers
- return an approve or decline decision inside a strict latency budget
- monitor drift, quality, latency, and alerting continuously

The scoring path in this reference implementation is local and runnable. The provider layer is structured so you can switch tool choices in configuration instead of rewriting business logic.

## 2. End-to-End Data Flow

1. A payment authorization request is emitted into the configured streaming system.
2. The ingestion adapter reads the transaction from Kafka, Kinesis, or Event Hub.
3. The online feature store updates Redis-backed velocity counters such as transaction counts and amount sums for 1 minute, 5 minute, and 60 minute windows.
4. The historical feature store retrieves point-in-time features from Feast, Snowflake, or PostgreSQL.
5. The feature builder combines streaming and historical features into a flat model-ready vector.
6. The scoring service runs:
   - a primary supervised model: LightGBM or XGBoost
   - an anomaly model: Isolation Forest
   - a rare-pattern layer: Autoencoder placeholder contract
7. The ensemble score is compared against the configured risk threshold.
8. The API returns the decision with score, feature-level explanation summary, model version, and latency.
9. Monitoring captures latency and prediction metadata for Prometheus, Grafana, Evidently, and Arize Phoenix style workflows.
10. Retraining is orchestrated by Airflow or Kubeflow, then tracked in MLflow or W&B, and registered in MLflow Registry or SageMaker Model Registry.

## 3. Architecture Layers

### Data Ingestion

- `src/fraud_detection/providers/ingestion.py`
- Providers implemented:
  - Kafka
  - AWS Kinesis
  - Azure Event Hub

The implementation uses an adapter interface so the rest of the system depends only on `publish()` and `consume()`. Kafka, Kinesis, and Event Hub now attempt real client initialization first, then fall back to the in-memory path when the external backend is unavailable.

### Real-Time Features

- `src/fraud_detection/providers/stores.py`

Redis is modeled as the online store. The provider now attempts a real Redis connection first and uses sorted sets for velocity windows. If Redis is unavailable, the adapter falls back to in-memory state and still computes:

- `txn_count_1m`
- `txn_count_5m`
- `txn_count_60m`
- `amount_sum_1m`
- `amount_sum_5m`
- `amount_sum_60m`

This is the critical low-latency layer. In a production Redis deployment, the same contract can be moved to Lua scripts, Redis Functions, or dedicated stream consumers for stronger atomicity and scale.

### Historical Features

Historical provider contracts are included for:

- Feast
- Snowflake
- PostgreSQL

Historical retrieval is now more concrete:

- Feast reads from a local offline dataset at `infra/feast/data/customer_features.csv`
- Snowflake attempts a real SQL query against a `customer_features` table
- PostgreSQL attempts a real SQL query against a `customer_features` table
- all providers fall back to deterministic defaults if the external backend is unavailable

### Feature Engineering

- `src/fraud_detection/features.py`
- `src/fraud_detection/feature_engines.py`
- `src/fraud_detection/training/data_factory.py`

Configured tools:

- pandas for local development and batch simulation
- PySpark as the intended batch production engine
- Flink as the intended streaming feature engine

The repository resolves batch and stream engines through provider builders. pandas and PySpark now both produce the same engineered velocity-ratio features in the local reference implementation, while Flink remains a stream-pipeline contract and extension point.

### Modeling

- `src/fraud_detection/modeling.py`

Implemented model stack:

- primary supervised model:
  - LightGBM
  - XGBoost
  - logistic regression fallback when the boosting libraries are unavailable
- anomaly layer:
  - Isolation Forest
- rare fraud pattern layer:
  - autoencoder contract represented by a thresholded reconstruction-error approximation

This gives you an actual ensemble path now while preserving the intended architecture for a later PyTorch autoencoder replacement. The velocity-ratio features generated by the feature-engine layer are now part of the trained model schema instead of being ignored.

### Training Platform

- `src/fraud_detection/training/platforms.py`

Configured platform adapters:

- SageMaker
- Vertex AI
- Databricks
- AzureML

The code still submits symbolic job URIs for managed training platforms. That layer remains a provider contract rather than a live cloud job integration.

### Experiment Tracking

- `src/fraud_detection/tracking.py`

Supported trackers:

- MLflow
- Weights & Biases

The experiment tracking layer now attempts real MLflow and Weights & Biases logging first. If the backend is unavailable, it falls back to local artifact files so the training pipeline remains runnable.

### Model Registry

Supported registries:

- MLflow Registry
- SageMaker Model Registry

The MLflow registry path now attempts a real model-version registration first and falls back to a symbolic registration URI when no backend is available. SageMaker registry remains a symbolic contract.

### Serving

- `src/fraud_detection/api.py`
- `src/fraud_detection/scoring.py`
- `src/fraud_detection/serving.py`

Serving stack:

- FastAPI for the synchronous scoring endpoint
- gRPC is represented as a configuration flag and architecture choice for internal service-to-service calls

Serving adapters are now resolved through a builder so the active HTTP and internal RPC setup can be inspected from configuration.

The main endpoint is:

- `POST /score`

The service returns:

- risk score
- approve or decline decision
- explanation summary
- latency in milliseconds
- model version
- provider stack metadata

### Explainability

Regulatory explainability is represented in the response through explanation fields derived from the model outputs and important behavior signals. The provider now attempts real SHAP explanations when the dependency and model path support it, and falls back to a deterministic explanation summary otherwise.

- `src/fraud_detection/explainability.py`

Explainability is now provider-driven and enabled or disabled from config.

### Monitoring and Drift Detection

- `src/fraud_detection/monitoring.py`
- `src/fraud_detection/observability.py`
- `src/fraud_detection/alerting.py`

Included tools:

- Evidently AI
- Arize Phoenix
- Prometheus
- Grafana
- PagerDuty
- OpsGenie
- Slack

The reference implementation resolves monitoring sinks and alert channels from configuration. It currently:

- records prediction counts
- checks P99-style latency boundary per decision
- writes drift summaries
- attempts outbound PagerDuty, OpsGenie, and Slack calls when latency breaches the SLA
- preserves artifact logs as a local fallback trail

This is intentionally simple but matches the correct responsibility split for a production system.

### Orchestration

- `dags/retraining_dag.py`
- `kubeflow/pipeline.py`

Artifacts included for:

- Apache Airflow
- Kubeflow Pipelines

Airflow is implemented as the primary scheduled retraining example. Kubeflow is represented as a pipeline contract scaffold for cluster-native ML workflows.

### CI/CD

Artifacts included for:

- GitHub Actions
- ArgoCD

CI compiles the Python package. CD is represented by an ArgoCD application that syncs the Kubernetes manifests.

### Infrastructure

Artifacts included for:

- Docker
- Kubernetes
- Terraform

These files show the standard deployment substrate for low-latency fraud scoring services.

## 4. Configuration-Driven Tool Selection

The main design requirement you added is implemented in `configs/platform.example.yaml` and `src/fraud_detection/config.py`.

You can choose tools by editing config only. Examples:

- change ingestion:
  - `provider: kafka`
  - `provider: kinesis`
  - `provider: event_hub`
- change historical feature source:
  - `primary_provider: feast`
  - `primary_provider: snowflake`
  - `primary_provider: postgres`
- change primary model:
  - `primary_model: lightgbm`
  - `primary_model: xgboost`
- change experiment tracker:
  - `provider: mlflow`
  - `provider: wandb`
- change training platform:
  - `provider: sagemaker`
  - `provider: vertex_ai`
  - `provider: databricks`
  - `provider: azureml`
- enable or disable explainability:
  - `enabled: true`
  - `enabled: false`
- change batch engine:
  - `batch_provider: pandas`
  - `batch_provider: pyspark`
- change stream engine:
  - `stream_provider: flink`
  - `stream_provider: pandas`

The code paths are wired through factory builders, so the tool choice is resolved centrally from configuration. For several layers the runtime now prefers the real backend and automatically falls back to the local reference implementation when the external dependency is unreachable.

## 5. Repository Structure

```text
configs/
  platform.example.yaml
docs/
  architecture.md
src/fraud_detection/
  api.py
  cli.py
  config.py
  consumer.py
  features.py
  main.py
  modeling.py
  monitoring.py
  pipeline.py
  scoring.py
  schemas.py
  providers/
    ingestion.py
    stores.py
  training/
    data_factory.py
    platforms.py
dags/
  retraining_dag.py
kubeflow/
  pipeline.py
infra/
  docker/Dockerfile
  kubernetes/
  terraform/
.github/workflows/
argocd/
```

## 6. What Is Fully Implemented vs Scaffolded

Fully implemented and runnable locally:

- configuration system
- provider factories
- feature engine factories
- explainability provider factory
- monitoring sink factories
- alert channel factories
- synthetic training pipeline
- model persistence
- real-time scoring path
- FastAPI service
- stream consumer demo
- drift and alert artifacts
- Feast-style local offline feature retrieval
- import-safe FastAPI application lifecycle

Scaffolded with production extension points:

- managed training-platform job submission
- real Feast online feature service integration
- real gRPC server
- full PyTorch autoencoder training
- complete Phoenix integration
- production-grade Prometheus and Grafana provisioning
- SageMaker model registry integration beyond symbolic registration

This is the correct boundary for a serious reference project: the architecture is complete, the code is executable, and each enterprise tool is represented with a clean replacement point.
