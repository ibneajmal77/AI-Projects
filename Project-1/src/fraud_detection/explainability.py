from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from fraud_detection.config import ExplainabilityConfig

try:
    import pandas as pd
    import shap
except Exception:  # pragma: no cover
    pd = None
    shap = None


class ExplainabilityProvider(ABC):
    @abstractmethod
    def explain(
        self,
        feature_values: dict[str, float | int | str],
        base_explanations: dict[str, float],
        *,
        model: Any | None = None,
        feature_names: list[str] | None = None,
    ) -> dict[str, float]:
        raise NotImplementedError


class ShapExplainabilityProvider(ExplainabilityProvider):
    """
    Lightweight SHAP-compatible placeholder.
    In production this would call shap.TreeExplainer on the active model.
    """

    def __init__(self, top_k_features: int, enabled: bool) -> None:
        self.top_k_features = top_k_features
        self.enabled = enabled

    def explain(
        self,
        feature_values: dict[str, float | int | str],
        base_explanations: dict[str, float],
        *,
        model: Any | None = None,
        feature_names: list[str] | None = None,
    ) -> dict[str, float]:
        if not self.enabled:
            return {}

        if shap is not None and pd is not None and model is not None and feature_names is not None:
            try:
                frame = pd.DataFrame([{name: float(feature_values[name]) for name in feature_names}])
                explainer = shap.Explainer(model, frame)
                values = explainer(frame)
                contributions = {
                    feature_names[index]: abs(float(values.values[0][index]))
                    for index in range(len(feature_names))
                }
                top_items = sorted(contributions.items(), key=lambda item: item[1], reverse=True)[
                    : self.top_k_features
                ]
                output = {name: round(score, 4) for name, score in top_items}
                output.update(base_explanations)
                return output
            except Exception:
                pass

        shap_like_scores = {
            "amount": abs(float(feature_values["amount"])) / 1000,
            "amount_z_score": abs(float(feature_values["amount_z_score"])) / 10,
            "txn_count_5m": abs(float(feature_values["txn_count_5m"])) / 10,
            "chargeback_ratio_90d": abs(float(feature_values["chargeback_ratio_90d"])) * 2,
            "amount_vs_avg_ratio": abs(float(feature_values["amount_vs_avg_ratio"])) / 10,
            "is_cross_border": abs(float(feature_values["is_cross_border"])) * 0.2,
        }
        top_items = sorted(shap_like_scores.items(), key=lambda item: item[1], reverse=True)[
            : self.top_k_features
        ]
        output = {name: round(score, 4) for name, score in top_items}
        output.update(base_explanations)
        return output


def build_explainability_provider(config: ExplainabilityConfig) -> ExplainabilityProvider:
    mapping: dict[str, type[ExplainabilityProvider]] = {
        "shap": ShapExplainabilityProvider,
    }
    return mapping[config.provider](config.top_k_features, config.enabled)
