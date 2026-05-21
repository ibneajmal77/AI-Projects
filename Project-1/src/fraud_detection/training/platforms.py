from __future__ import annotations

from abc import ABC, abstractmethod

from fraud_detection.config import TrainingPlatformConfig


class TrainingPlatform(ABC):
    @abstractmethod
    def submit_training_job(self, job_name: str) -> str:
        raise NotImplementedError


class SageMakerTrainingPlatform(TrainingPlatform):
    def submit_training_job(self, job_name: str) -> str:
        return f"sagemaker://training-jobs/{job_name}"


class VertexAITrainingPlatform(TrainingPlatform):
    def submit_training_job(self, job_name: str) -> str:
        return f"vertexai://custom-jobs/{job_name}"


class DatabricksTrainingPlatform(TrainingPlatform):
    def submit_training_job(self, job_name: str) -> str:
        return f"databricks://jobs/{job_name}"


class AzureMLTrainingPlatform(TrainingPlatform):
    def submit_training_job(self, job_name: str) -> str:
        return f"azureml://jobs/{job_name}"


def build_training_platform(config: TrainingPlatformConfig) -> TrainingPlatform:
    providers: dict[str, type[TrainingPlatform]] = {
        "sagemaker": SageMakerTrainingPlatform,
        "vertex_ai": VertexAITrainingPlatform,
        "databricks": DatabricksTrainingPlatform,
        "azureml": AzureMLTrainingPlatform,
    }
    return providers[config.provider]()
