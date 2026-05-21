from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd

from fraud_detection.config import FeatureEngineeringConfig


class BatchFeatureEngine(ABC):
    @abstractmethod
    def prepare_training_frame(self, dataframe: pd.DataFrame) -> pd.DataFrame:
        raise NotImplementedError


class PandasBatchFeatureEngine(BatchFeatureEngine):
    def prepare_training_frame(self, dataframe: pd.DataFrame) -> pd.DataFrame:
        prepared = dataframe.copy()
        prepared["amount_velocity_ratio"] = prepared["amount_sum_5m"] / prepared["amount"].clip(lower=1.0)
        prepared["amount_velocity_ratio_30d"] = (
            prepared["amount_sum_60m"] / prepared["avg_amount_30d"].clip(lower=1.0)
        )
        return prepared


class PySparkBatchFeatureEngine(BatchFeatureEngine):
    """
    Contract-compatible placeholder for a Spark implementation.
    The transformation is kept equivalent to the pandas path for local execution.
    """

    def prepare_training_frame(self, dataframe: pd.DataFrame) -> pd.DataFrame:
        prepared = dataframe.copy()
        prepared["amount_velocity_ratio"] = prepared["amount_sum_5m"] / prepared["amount"].clip(lower=1.0)
        prepared["amount_velocity_ratio_30d"] = (
            prepared["amount_sum_60m"] / prepared["avg_amount_30d"].clip(lower=1.0)
        )
        return prepared


class StreamFeatureEngine(ABC):
    @abstractmethod
    def describe_pipeline(self) -> dict[str, str]:
        raise NotImplementedError


class FlinkStreamFeatureEngine(StreamFeatureEngine):
    def describe_pipeline(self) -> dict[str, str]:
        return {
            "engine": "flink",
            "pattern": "keyed stream -> event time windows -> Redis sink",
        }


class PandasStreamFeatureEngine(StreamFeatureEngine):
    def describe_pipeline(self) -> dict[str, str]:
        return {
            "engine": "pandas",
            "pattern": "local in-process feature updates for dev/test",
        }


def build_batch_feature_engine(config: FeatureEngineeringConfig) -> BatchFeatureEngine:
    mapping: dict[str, type[BatchFeatureEngine]] = {
        "pandas": PandasBatchFeatureEngine,
        "pyspark": PySparkBatchFeatureEngine,
    }
    return mapping[config.batch_provider]()


def build_stream_feature_engine(config: FeatureEngineeringConfig) -> StreamFeatureEngine:
    mapping: dict[str, type[StreamFeatureEngine]] = {
        "flink": FlinkStreamFeatureEngine,
        "pandas": PandasStreamFeatureEngine,
    }
    return mapping[config.stream_provider]()
