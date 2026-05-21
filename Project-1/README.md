# Real-Time Fraud Detection Platform

This repository contains a configuration-driven reference implementation of a real-time fraud detection system with:

- Streaming ingestion provider adapters for Kafka, AWS Kinesis, and Azure Event Hub
- Online features via Redis with in-memory fallback
- Historical features via Feast-style local offline data, Snowflake, and PostgreSQL adapters
- Feature engineering hooks for pandas, PySpark, and Flink
- Modeling layer for XGBoost, LightGBM, Isolation Forest, and an Autoencoder stub
- Training platform adapters for SageMaker, Vertex AI, Databricks, and AzureML
- Experiment tracking adapters for MLflow and Weights & Biases with local fallback
- Registry adapters for MLflow Registry and SageMaker Model Registry
- FastAPI scoring service with SHAP-capable explainability output
- Monitoring hooks for Evidently, Arize Phoenix, Prometheus, Grafana, PagerDuty, OpsGenie, and Slack
- Orchestration artifacts for Airflow and Kubeflow
- Delivery artifacts for Docker, Kubernetes, Terraform, GitHub Actions, and ArgoCD

Start with [docs/architecture.md](/D:/Projects/Project1/docs/architecture.md).
For the visual system flow, see [docs/architecture-diagram.md](/D:/Projects/Project1/docs/architecture-diagram.md).
For the realistic blueprint-style diagram, see [docs/architecture-visual.md](/D:/Projects/Project1/docs/architecture-visual.md).
For the most detailed tree-style breakdown, see [docs/architecture-tree.md](/D:/Projects/Project1/docs/architecture-tree.md).
For the top-to-bottom tree visual, see [docs/architecture-tree-visual.md](/D:/Projects/Project1/docs/architecture-tree-visual.md).
For the true branching tree version, see [docs/architecture-tree-structured.md](/D:/Projects/Project1/docs/architecture-tree-structured.md).
