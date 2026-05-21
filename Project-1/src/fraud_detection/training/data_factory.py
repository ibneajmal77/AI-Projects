from __future__ import annotations

import numpy as np
import pandas as pd

from fraud_detection.modeling import FEATURE_COLUMNS


def generate_training_dataset(rows: int = 5000) -> pd.DataFrame:
    """
    Synthetic training data keeps the repository runnable without external datasets.
    Replace with point-in-time correct feature extraction from the historical store.
    """

    rng = np.random.default_rng(42)
    dataframe = pd.DataFrame(
        {
            "amount": rng.gamma(shape=2.0, scale=80.0, size=rows),
            "avg_amount_30d": rng.normal(loc=120.0, scale=40.0, size=rows).clip(10, None),
            "std_amount_30d": rng.normal(loc=35.0, scale=12.0, size=rows).clip(5, None),
            "txn_count_30d": rng.integers(1, 180, size=rows),
            "chargeback_ratio_90d": rng.uniform(0.0, 0.25, size=rows),
            "card_age_days": rng.integers(1, 1200, size=rows),
            "amount_velocity_ratio_30d": rng.uniform(0.1, 4.0, size=rows),
            "txn_count_1m": rng.integers(0, 6, size=rows),
            "txn_count_5m": rng.integers(0, 15, size=rows),
            "txn_count_60m": rng.integers(0, 80, size=rows),
            "amount_sum_1m": rng.gamma(shape=2.0, scale=100.0, size=rows),
            "amount_sum_5m": rng.gamma(shape=2.0, scale=180.0, size=rows),
            "amount_sum_60m": rng.gamma(shape=2.0, scale=400.0, size=rows),
            "amount_vs_avg_ratio": rng.uniform(0.1, 6.0, size=rows),
            "amount_velocity_ratio": rng.uniform(0.1, 10.0, size=rows),
            "amount_z_score": rng.normal(loc=0.0, scale=2.0, size=rows),
            "is_cross_border": rng.integers(0, 2, size=rows),
            "channel_card_present": rng.integers(0, 2, size=rows),
            "channel_ecommerce": rng.integers(0, 2, size=rows),
        }
    )
    fraud_rule = (
        (dataframe["amount"] > 250)
        & (dataframe["amount_z_score"] > 1.8)
        & ((dataframe["txn_count_5m"] > 6) | (dataframe["chargeback_ratio_90d"] > 0.12))
    )
    dataframe["label"] = fraud_rule.astype(int)
    return dataframe[FEATURE_COLUMNS + ["label"]]
