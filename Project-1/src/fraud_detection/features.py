from __future__ import annotations

from fraud_detection.schemas import FeatureVector, HistoricalFeatureRow, TransactionEvent


def build_feature_vector(
    event: TransactionEvent,
    online_features: dict[str, float],
    historical_features: HistoricalFeatureRow,
) -> FeatureVector:
    """
    Compose streaming and historical features into a single vector.
    The output is intentionally flat because tree models expect column-like inputs.
    """

    avg_amount = historical_features.avg_amount_30d or 1.0
    amount_z_score = (event.amount - historical_features.avg_amount_30d) / max(
        historical_features.std_amount_30d, 1.0
    )
    values: dict[str, float | int | str] = {
        "amount": event.amount,
        "avg_amount_30d": historical_features.avg_amount_30d,
        "std_amount_30d": historical_features.std_amount_30d,
        "txn_count_30d": historical_features.txn_count_30d,
        "chargeback_ratio_90d": historical_features.chargeback_ratio_90d,
        "card_age_days": historical_features.card_age_days,
        "amount_velocity_ratio_30d": historical_features.amount_velocity_ratio_30d,
        "txn_count_1m": online_features["txn_count_1m"],
        "txn_count_5m": online_features["txn_count_5m"],
        "txn_count_60m": online_features["txn_count_60m"],
        "amount_sum_1m": online_features["amount_sum_1m"],
        "amount_sum_5m": online_features["amount_sum_5m"],
        "amount_sum_60m": online_features["amount_sum_60m"],
        "amount_vs_avg_ratio": event.amount / avg_amount,
        "amount_velocity_ratio": online_features["amount_sum_5m"] / max(event.amount, 1.0),
        "amount_z_score": amount_z_score,
        "is_cross_border": int(event.country != "US"),
        "channel_card_present": int(event.channel.lower() == "pos"),
        "channel_ecommerce": int(event.channel.lower() == "ecommerce"),
    }
    return FeatureVector(
        transaction_id=event.transaction_id,
        customer_id=event.customer_id,
        values=values,
    )
