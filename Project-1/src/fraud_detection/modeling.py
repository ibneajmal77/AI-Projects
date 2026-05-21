from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression

from fraud_detection.config import ModelingConfig

try:
    from lightgbm import LGBMClassifier
except Exception:  # pragma: no cover - dependency may be unavailable during static review
    LGBMClassifier = None

try:
    from xgboost import XGBClassifier
except Exception:  # pragma: no cover
    XGBClassifier = None


FEATURE_COLUMNS = [
    "amount",
    "avg_amount_30d",
    "std_amount_30d",
    "txn_count_30d",
    "chargeback_ratio_90d",
    "card_age_days",
    "amount_velocity_ratio_30d",
    "txn_count_1m",
    "txn_count_5m",
    "txn_count_60m",
    "amount_sum_1m",
    "amount_sum_5m",
    "amount_sum_60m",
    "amount_vs_avg_ratio",
    "amount_velocity_ratio",
    "amount_z_score",
    "is_cross_border",
    "channel_card_present",
    "channel_ecommerce",
]


@dataclass
class FraudModelBundle:
    primary_model: Any
    anomaly_model: IsolationForest
    autoencoder_threshold: float
    feature_names: list[str]
    version: str

    def save(self, artifact_dir: str | Path) -> None:
        output = Path(artifact_dir)
        output.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, output / "model_bundle.joblib")

    @classmethod
    def load(cls, artifact_dir: str | Path) -> "FraudModelBundle":
        return joblib.load(Path(artifact_dir) / "model_bundle.joblib")


def train_models(dataframe: pd.DataFrame, config: ModelingConfig) -> FraudModelBundle:
    x = dataframe[FEATURE_COLUMNS]
    y = dataframe["label"]

    if config.primary_model == "lightgbm" and LGBMClassifier is not None:
        primary_model = LGBMClassifier(
            n_estimators=150,
            learning_rate=0.08,
            max_depth=6,
            random_state=42,
        )
    elif config.primary_model == "xgboost" and XGBClassifier is not None:
        primary_model = XGBClassifier(
            n_estimators=150,
            learning_rate=0.08,
            max_depth=6,
            random_state=42,
            eval_metric="logloss",
        )
    else:
        # Fallback keeps the project runnable even if the gradient boosting library
        # is not installed yet in the target environment.
        primary_model = LogisticRegression(max_iter=500)

    primary_model.fit(x, y)

    anomaly_model = IsolationForest(contamination=0.03, random_state=42)
    anomaly_model.fit(x)

    autoencoder_threshold = _estimate_autoencoder_threshold(x)
    return FraudModelBundle(
        primary_model=primary_model,
        anomaly_model=anomaly_model,
        autoencoder_threshold=autoencoder_threshold,
        feature_names=FEATURE_COLUMNS,
        version="v1.0.0",
    )


def score_features(model_bundle: FraudModelBundle, feature_values: dict[str, float | int | str]) -> tuple[float, dict[str, float]]:
    x = pd.DataFrame([{name: float(feature_values[name]) for name in model_bundle.feature_names}])
    primary_probability = float(model_bundle.primary_model.predict_proba(x)[0][1])

    anomaly_signal = float(model_bundle.anomaly_model.decision_function(x)[0])
    anomaly_risk = float(np.clip(1.0 - (anomaly_signal + 0.5), 0.0, 1.0))

    reconstruction_error = _pseudo_autoencoder_error(x)
    autoencoder_risk = float(reconstruction_error > model_bundle.autoencoder_threshold)

    ensemble_score = float(np.clip((0.75 * primary_probability) + (0.15 * anomaly_risk) + (0.10 * autoencoder_risk), 0.0, 1.0))
    explanations = {
        "primary_probability": round(primary_probability, 4),
        "anomaly_risk": round(anomaly_risk, 4),
        "autoencoder_risk": round(autoencoder_risk, 4),
        "amount": float(feature_values["amount"]),
        "amount_z_score": float(feature_values["amount_z_score"]),
        "txn_count_5m": float(feature_values["txn_count_5m"]),
        "chargeback_ratio_90d": float(feature_values["chargeback_ratio_90d"]),
    }
    return ensemble_score, explanations


def _estimate_autoencoder_threshold(features: pd.DataFrame) -> float:
    errors = np.abs(features - features.mean()).mean(axis=1)
    return float(np.quantile(errors, 0.97))


def _pseudo_autoencoder_error(features: pd.DataFrame) -> float:
    return float(np.abs(features - features.mean()).mean(axis=1).iloc[0])
