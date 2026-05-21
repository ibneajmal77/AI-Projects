from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

import mlflow

from fraud_detection.config import ExperimentTrackingConfig, ModelRegistryConfig

try:
    from mlflow import MlflowClient
except Exception:  # pragma: no cover
    MlflowClient = None

try:
    import wandb
except Exception:  # pragma: no cover
    wandb = None


class ExperimentTracker(ABC):
    @abstractmethod
    def log_run(self, metrics: dict[str, float], params: dict[str, str]) -> None:
        raise NotImplementedError


class MLflowTracker(ExperimentTracker):
    def __init__(self, tracking_uri: str, experiment_name: str) -> None:
        self.tracking_uri = tracking_uri
        self.experiment_name = experiment_name

    def log_run(self, metrics: dict[str, float], params: dict[str, str]) -> None:
        try:
            mlflow.set_tracking_uri(self.tracking_uri)
            mlflow.set_experiment(self.experiment_name)
            with mlflow.start_run():
                mlflow.log_metrics(metrics)
                mlflow.log_params(params)
            return
        except Exception:
            Path("artifacts").mkdir(exist_ok=True)
            Path("artifacts/mlflow_run.txt").write_text(
                f"tracking_uri={self.tracking_uri}\nexperiment={self.experiment_name}\nmetrics={metrics}\nparams={params}\n",
                encoding="utf-8",
            )


class WandbTracker(ExperimentTracker):
    def __init__(self, project: str, entity: str) -> None:
        self.project = project
        self.entity = entity

    def log_run(self, metrics: dict[str, float], params: dict[str, str]) -> None:
        if wandb is not None:
            try:
                run = wandb.init(project=self.project, entity=self.entity, reinit=True)
                wandb.config.update(params)
                wandb.log(metrics)
                run.finish()
                return
            except Exception:
                pass
        Path("artifacts").mkdir(exist_ok=True)
        Path("artifacts/wandb_run.txt").write_text(
            f"project={self.project}\nentity={self.entity}\nmetrics={metrics}\nparams={params}\n",
            encoding="utf-8",
        )


class ModelRegistry(ABC):
    @abstractmethod
    def register(self, model_uri: str, version: str) -> str:
        raise NotImplementedError


class MLflowModelRegistry(ModelRegistry):
    def __init__(self, model_name: str, tracking_uri: str | None = None) -> None:
        self.model_name = model_name
        self.tracking_uri = tracking_uri

    def register(self, model_uri: str, version: str) -> str:
        if MlflowClient is not None and self.tracking_uri is not None:
            try:
                mlflow.set_tracking_uri(self.tracking_uri)
                client = MlflowClient()
                try:
                    client.create_registered_model(self.model_name)
                except Exception:
                    pass
                model_version = client.create_model_version(
                    name=self.model_name,
                    source=model_uri,
                    run_id=None,
                )
                return f"models:/{self.model_name}/{model_version.version}"
            except Exception:
                pass
        return f"models:/{self.model_name}/{version}?source={model_uri}"


class SageMakerModelRegistry(ModelRegistry):
    def __init__(self, package_group_name: str) -> None:
        self.package_group_name = package_group_name

    def register(self, model_uri: str, version: str) -> str:
        return f"sagemaker://model-package-group/{self.package_group_name}/{version}?source={model_uri}"


def build_experiment_tracker(config: ExperimentTrackingConfig) -> ExperimentTracker:
    if config.provider == "mlflow":
        return MLflowTracker(config.mlflow.tracking_uri, config.mlflow.experiment_name)
    return WandbTracker(config.wandb.project, config.wandb.entity)


def build_model_registry(config: ModelRegistryConfig) -> ModelRegistry:
    if config.provider == "mlflow":
        return MLflowModelRegistry(config.mlflow.registered_model_name, "file:./mlruns")
    return SageMakerModelRegistry(config.sagemaker.package_group_name)
