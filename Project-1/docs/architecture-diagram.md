# Real-Time Fraud Detection Flow Diagram

This document provides a complete flow diagram of the project so you can understand the end-to-end architecture, runtime request path, training pipeline, monitoring loop, and deployment flow.

## 1. End-to-End Platform Diagram

```mermaid
flowchart TB
    subgraph Clients["Clients and Upstream Systems"]
        POS["POS / ATM / Branch"]
        WEB["Web Checkout"]
        APP["Mobile App"]
        GATEWAY["Payment Gateway / Core Banking System"]
    end

    subgraph Ingestion["Data Ingestion Layer"]
        KAFKA["Apache Kafka"]
        KINESIS["AWS Kinesis"]
        EVENTHUB["Azure Event Hub"]
        INGEST_CFG["Config-Driven Ingestion Provider"]
    end

    subgraph Streaming["Streaming and Online Feature Layer"]
        CONSUMER["Stream Consumer / Scoring Worker"]
        FLINK["Flink Streaming Engine"]
        REDIS["Redis Online Feature Store"]
        VELOCITY["Velocity Features
txn count 1m / 5m / 60m
amount sum 1m / 5m / 60m"]
    end

    subgraph Historical["Historical Features Layer"]
        FEAST["Feast Feature Store"]
        SNOWFLAKE["Snowflake"]
        POSTGRES["PostgreSQL"]
        HIST_CFG["Config-Driven Historical Provider"]
    end

    subgraph FeatureEng["Feature Engineering Layer"]
        PANDAS["pandas Dev/Test Engine"]
        PYSPARK["PySpark Batch Engine"]
        FEATURE_BUILDER["Feature Builder
joins online + historical features"]
    end

    subgraph Serving["Real-Time Serving Layer"]
        FASTAPI["FastAPI Scoring API"]
        GRPC["gRPC Internal Service Contract"]
        SCORER["Fraud Scoring Service"]
        EXPLAIN["Explainability Provider
SHAP / fallback"]
    end

    subgraph Models["Modeling Layer"]
        LGBM["LightGBM"]
        XGB["XGBoost"]
        IFOR["Isolation Forest"]
        AE["PyTorch Autoencoder Contract"]
        ENSEMBLE["Risk Ensemble"]
    end

    subgraph Decisions["Decision Layer"]
        SCORE["Risk Score"]
        RULES["Threshold / Policy Decision"]
        APPROVE["Approve"]
        REVIEW["Manual Review"]
        DECLINE["Decline"]
    end

    subgraph Observability["Monitoring and Alerting"]
        EVIDENTLY["Evidently AI"]
        PHOENIX["Arize Phoenix"]
        PROM["Prometheus"]
        GRAFANA["Grafana"]
        PD["PagerDuty"]
        OG["OpsGenie"]
        SLACK["Slack"]
    end

    subgraph Training["Training and Retraining"]
        AIRFLOW["Airflow Retraining DAG"]
        KUBEFLOW["Kubeflow Pipeline"]
        DATASET["Training Dataset Builder"]
        TRAIN_ENGINE["Training Platform Adapter"]
        SM["SageMaker"]
        VERTEX["Vertex AI"]
        DBX["Databricks"]
        AZML["AzureML"]
    end

    subgraph Registry["Experiment Tracking and Registry"]
        MLFLOW["MLflow Tracking"]
        WANDB["Weights & Biases"]
        MLR["MLflow Registry"]
        SMR["SageMaker Model Registry"]
        ARTIFACTS["Model Artifacts"]
    end

    subgraph Deploy["CI/CD and Infrastructure"]
        GHA["GitHub Actions"]
        ARGO["ArgoCD"]
        DOCKER["Docker"]
        K8S["Kubernetes / EKS / AKS"]
        TF["Terraform"]
    end

    POS --> GATEWAY
    WEB --> GATEWAY
    APP --> GATEWAY

    GATEWAY --> KAFKA
    GATEWAY --> KINESIS
    GATEWAY --> EVENTHUB

    KAFKA --> INGEST_CFG
    KINESIS --> INGEST_CFG
    EVENTHUB --> INGEST_CFG
    INGEST_CFG --> CONSUMER

    CONSUMER --> FLINK
    CONSUMER --> REDIS
    REDIS --> VELOCITY
    VELOCITY --> FEATURE_BUILDER

    FEAST --> HIST_CFG
    SNOWFLAKE --> HIST_CFG
    POSTGRES --> HIST_CFG
    HIST_CFG --> FEATURE_BUILDER

    PANDAS --> FEATURE_BUILDER
    PYSPARK --> FEATURE_BUILDER
    FEATURE_BUILDER --> SCORER

    FASTAPI --> SCORER
    GRPC --> SCORER

    SCORER --> LGBM
    SCORER --> XGB
    SCORER --> IFOR
    SCORER --> AE
    LGBM --> ENSEMBLE
    XGB --> ENSEMBLE
    IFOR --> ENSEMBLE
    AE --> ENSEMBLE
    ENSEMBLE --> SCORE
    SCORER --> EXPLAIN

    SCORE --> RULES
    RULES --> APPROVE
    RULES --> REVIEW
    RULES --> DECLINE

    SCORER --> EVIDENTLY
    SCORER --> PHOENIX
    SCORER --> PROM
    PROM --> GRAFANA
    SCORER --> PD
    SCORER --> OG
    SCORER --> SLACK

    AIRFLOW --> DATASET
    KUBEFLOW --> DATASET
    DATASET --> TRAIN_ENGINE
    TRAIN_ENGINE --> SM
    TRAIN_ENGINE --> VERTEX
    TRAIN_ENGINE --> DBX
    TRAIN_ENGINE --> AZML

    DATASET --> LGBM
    DATASET --> XGB
    DATASET --> IFOR
    DATASET --> AE

    LGBM --> MLFLOW
    XGB --> MLFLOW
    IFOR --> MLFLOW
    AE --> MLFLOW
    LGBM --> WANDB
    XGB --> WANDB
    AE --> WANDB

    MLFLOW --> MLR
    MLFLOW --> ARTIFACTS
    WANDB --> ARTIFACTS
    ARTIFACTS --> SMR
    MLR --> FASTAPI
    SMR --> FASTAPI

    GHA --> DOCKER
    DOCKER --> ARGO
    ARGO --> K8S
    TF --> K8S
    K8S --> FASTAPI
```

## 2. Real-Time Decision Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / Payment Gateway
    participant I as Ingestion Provider
    participant S as Scoring Service
    participant R as Redis Online Store
    participant H as Historical Store
    participant M as Model Ensemble
    participant E as Explainability
    participant O as Monitoring

    C->>I: Publish transaction event
    I->>S: Deliver transaction
    S->>R: Record transaction for velocity windows
    S->>R: Fetch 1m / 5m / 60m features
    S->>H: Fetch historical customer features
    H-->>S: Historical features
    R-->>S: Online velocity features
    S->>S: Build feature vector
    S->>M: Score with primary + anomaly + deep layer
    M-->>S: Risk score
    S->>E: Generate explanation
    E-->>S: Top contributing features
    S->>O: Emit metrics, traces, alerts, drift signals
    S-->>C: Approve / Review / Decline + score + explanation
```

## 3. Training and Retraining Flow

```mermaid
flowchart LR
    SCHED["Airflow / Kubeflow Scheduler"]
    HIST["Historical Data Sources"]
    FE["Feature Engineering
pandas / PySpark"]
    TRAIN["Model Training
LightGBM / XGBoost / Isolation Forest / Autoencoder"]
    TRACK["MLflow / W&B"]
    REG["MLflow Registry / SageMaker Registry"]
    DEPLOY["Deployment to Serving"]

    SCHED --> HIST
    HIST --> FE
    FE --> TRAIN
    TRAIN --> TRACK
    TRAIN --> REG
    REG --> DEPLOY
```

## 4. Configuration Control Plane

```mermaid
flowchart TD
    CFG["configs/platform.example.yaml"]
    PARSE["PlatformConfig Loader"]

    CFG --> PARSE

    PARSE --> ING["build_ingestion_provider()"]
    PARSE --> OSTORE["build_online_store()"]
    PARSE --> HSTORE["build_historical_store()"]
    PARSE --> BATCH["build_batch_feature_engine()"]
    PARSE --> STREAM["build_stream_feature_engine()"]
    PARSE --> EXPL["build_explainability_provider()"]
    PARSE --> TRACK["build_experiment_tracker()"]
    PARSE --> REG["build_model_registry()"]
    PARSE --> MON["build_monitoring_sinks()"]
    PARSE --> ALERT["build_alert_channels()"]
    PARSE --> SERVE["build_serving_adapters()"]
    PARSE --> TRAIN["build_training_platform()"]
```

## 5. Latency-Critical Path

For the `< 100ms` P99 target, the strict latency path is:

1. receive event
2. update or fetch Redis velocity features
3. fetch low-latency historical features
4. build model vector
5. run inference
6. compute explanation summary
7. return decision

The components that must stay fast are:

- ingestion consumer
- Redis online store
- historical feature lookup path
- model inference path
- explanation path
- network overhead in FastAPI / gRPC

## 6. How To Read This With The Repo

Use these files alongside the diagram:

- [architecture.md](/D:/Projects/Project1/docs/architecture.md)
- [configuration-reference.md](/D:/Projects/Project1/docs/configuration-reference.md)
- [implementation-gap-analysis.md](/D:/Projects/Project1/docs/implementation-gap-analysis.md)
- [api.py](/D:/Projects/Project1/src/fraud_detection/api.py)
- [scoring.py](/D:/Projects/Project1/src/fraud_detection/scoring.py)
- [ingestion.py](/D:/Projects/Project1/src/fraud_detection/providers/ingestion.py)
- [stores.py](/D:/Projects/Project1/src/fraud_detection/providers/stores.py)
