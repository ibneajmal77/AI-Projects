from __future__ import annotations

from pathlib import Path

from fraud_detection.config import PlatformConfig
from fraud_detection.feature_engines import build_batch_feature_engine, build_stream_feature_engine
from fraud_detection.modeling import FraudModelBundle, train_models
from fraud_detection.tracking import build_experiment_tracker, build_model_registry
from fraud_detection.training.data_factory import generate_training_dataset
from fraud_detection.training.platforms import build_training_platform


def train_and_register(config: PlatformConfig) -> str:
    artifact_dir = Path(config.modeling.artifact_dir)
    artifact_dir.mkdir(parents=True, exist_ok=True)

    platform = build_training_platform(config.training_platform)
    job_uri = platform.submit_training_job("fraud-training-job")

    dataset = generate_training_dataset()
    batch_engine = build_batch_feature_engine(config.feature_engineering)
    stream_engine = build_stream_feature_engine(config.feature_engineering)
    dataset = batch_engine.prepare_training_frame(dataset)
    model_bundle = train_models(dataset, config.modeling)
    model_bundle.save(artifact_dir)

    tracker = build_experiment_tracker(config.experiment_tracking)
    tracker.log_run(
        metrics={"rows": float(len(dataset)), "fraud_rate": float(dataset["label"].mean())},
        params={
            "job_uri": job_uri,
            "primary_model": config.modeling.primary_model,
            "secondary_model": config.modeling.secondary_model,
            "deep_model": config.modeling.deep_model,
            "batch_engine": config.feature_engineering.batch_provider,
            "stream_engine": stream_engine.describe_pipeline()["engine"],
        },
    )

    registry = build_model_registry(config.model_registry)
    return registry.register(str(artifact_dir / "model_bundle.joblib"), model_bundle.version)


def load_or_train_bundle(config: PlatformConfig) -> FraudModelBundle:
    model_path = Path(config.modeling.artifact_dir) / "model_bundle.joblib"
    if model_path.exists():
        return FraudModelBundle.load(config.modeling.artifact_dir)

    train_and_register(config)
    return FraudModelBundle.load(config.modeling.artifact_dir)
