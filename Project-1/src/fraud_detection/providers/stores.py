from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text

try:
    import redis as redis_lib
except Exception:  # pragma: no cover
    redis_lib = None

try:
    import snowflake.connector as snowflake_connector
except Exception:  # pragma: no cover
    snowflake_connector = None

from fraud_detection.config import HistoricalStoreConfig, OnlineStoreConfig
from fraud_detection.schemas import HistoricalFeatureRow, TransactionEvent


class OnlineFeatureStore(ABC):
    @abstractmethod
    def record_transaction(self, event: TransactionEvent) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_velocity_features(self, customer_id: str) -> dict[str, float]:
        raise NotImplementedError


class RedisOnlineFeatureStore(OnlineFeatureStore):
    """
    In production this adapter would talk to Redis.
    For local execution we keep state in memory while preserving the API shape.
    """

    def __init__(self, config: OnlineStoreConfig) -> None:
        self.config = config.redis
        self.events_by_customer: dict[str, list[TransactionEvent]] = defaultdict(list)
        self.redis_client = self._build_client()

    def record_transaction(self, event: TransactionEvent) -> None:
        if self.redis_client is not None:
            key = f"fraud:txn:{event.customer_id}"
            score = event.event_time.timestamp()
            self.redis_client.zadd(key, {event.model_dump_json(): score})
            self.redis_client.expire(key, self.config.ttl_seconds)
            return
        self.events_by_customer[event.customer_id].append(event)

    def get_velocity_features(self, customer_id: str) -> dict[str, float]:
        if self.redis_client is not None:
            return self._get_velocity_features_from_redis(customer_id)
        now_events = self.events_by_customer.get(customer_id, [])
        if not now_events:
            return _empty_velocity_features()

        latest_time = max(item.event_time for item in now_events)

        def aggregate(minutes: int) -> tuple[float, float]:
            start = latest_time - timedelta(minutes=minutes)
            filtered = [item for item in now_events if item.event_time >= start]
            return float(len(filtered)), float(sum(item.amount for item in filtered))

        count_1m, amount_1m = aggregate(1)
        count_5m, amount_5m = aggregate(5)
        count_60m, amount_60m = aggregate(60)
        return {
            "txn_count_1m": count_1m,
            "txn_count_5m": count_5m,
            "txn_count_60m": count_60m,
            "amount_sum_1m": amount_1m,
            "amount_sum_5m": amount_5m,
            "amount_sum_60m": amount_60m,
        }

    def _build_client(self):
        if redis_lib is None:
            return None
        try:
            client = redis_lib.Redis(
                host=self.config.host,
                port=self.config.port,
                db=self.config.db,
                decode_responses=True,
            )
            client.ping()
            return client
        except Exception:
            return None

    def _get_velocity_features_from_redis(self, customer_id: str) -> dict[str, float]:
        key = f"fraud:txn:{customer_id}"
        latest = self.redis_client.zrevrange(key, 0, 0, withscores=True)
        if not latest:
            return _empty_velocity_features()
        latest_time = latest[0][1]

        def aggregate(minutes: int) -> tuple[float, float]:
            start = latest_time - (minutes * 60)
            rows = self.redis_client.zrangebyscore(key, start, latest_time)
            events = [TransactionEvent.model_validate_json(item) for item in rows]
            return float(len(events)), float(sum(event.amount for event in events))

        count_1m, amount_1m = aggregate(1)
        count_5m, amount_5m = aggregate(5)
        count_60m, amount_60m = aggregate(60)
        return {
            "txn_count_1m": count_1m,
            "txn_count_5m": count_5m,
            "txn_count_60m": count_60m,
            "amount_sum_1m": amount_1m,
            "amount_sum_5m": amount_5m,
            "amount_sum_60m": amount_60m,
        }


class HistoricalFeatureStore(ABC):
    @abstractmethod
    def get_customer_features(self, customer_id: str) -> HistoricalFeatureRow:
        raise NotImplementedError


class FeastHistoricalStore(HistoricalFeatureStore):
    def __init__(self, config: HistoricalStoreConfig) -> None:
        self.repo_path = Path(config.feast.repo_path)

    def get_customer_features(self, customer_id: str) -> HistoricalFeatureRow:
        return _lookup_from_csv(self.repo_path / "data" / "customer_features.csv", customer_id)


class SnowflakeHistoricalStore(HistoricalFeatureStore):
    def __init__(self, config: HistoricalStoreConfig) -> None:
        self.config = config.snowflake

    def get_customer_features(self, customer_id: str) -> HistoricalFeatureRow:
        if snowflake_connector is not None:
            try:
                connection = snowflake_connector.connect(
                    account=self.config.account,
                    user=self.config.user,
                    password=self.config.password,
                    warehouse=self.config.warehouse,
                    database=self.config.database,
                    schema=self.config.schema,
                )
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        select customer_id, avg_amount_30d, std_amount_30d, txn_count_30d,
                               chargeback_ratio_90d, card_age_days, amount_velocity_ratio_30d
                        from customer_features
                        where customer_id = %s
                        """,
                        (customer_id,),
                    )
                    row = cursor.fetchone()
                connection.close()
                if row is not None:
                    return HistoricalFeatureRow(
                        customer_id=row[0],
                        avg_amount_30d=float(row[1]),
                        std_amount_30d=float(row[2]),
                        txn_count_30d=int(row[3]),
                        chargeback_ratio_90d=float(row[4]),
                        card_age_days=int(row[5]),
                        amount_velocity_ratio_30d=float(row[6]),
                    )
            except Exception:
                pass
        return _default_historical_features(customer_id)


class PostgresHistoricalStore(HistoricalFeatureStore):
    def __init__(self, config: HistoricalStoreConfig) -> None:
        self.config = config.postgres

    def get_customer_features(self, customer_id: str) -> HistoricalFeatureRow:
        try:
            engine = create_engine(self.config.dsn)
            with engine.connect() as connection:
                row = connection.execute(
                    text(
                        """
                        select customer_id, avg_amount_30d, std_amount_30d, txn_count_30d,
                               chargeback_ratio_90d, card_age_days, amount_velocity_ratio_30d
                        from customer_features
                        where customer_id = :customer_id
                        """
                    ),
                    {"customer_id": customer_id},
                ).mappings().first()
            if row is not None:
                return HistoricalFeatureRow(**row)
        except Exception:
            pass
        return _default_historical_features(customer_id)


def build_online_store(config: OnlineStoreConfig) -> OnlineFeatureStore:
    return RedisOnlineFeatureStore(config)


def build_historical_store(config: HistoricalStoreConfig) -> HistoricalFeatureStore:
    mapping: dict[str, type[HistoricalFeatureStore]] = {
        "feast": FeastHistoricalStore,
        "snowflake": SnowflakeHistoricalStore,
        "postgres": PostgresHistoricalStore,
    }
    return mapping[config.primary_provider](config)


def _default_historical_features(customer_id: str) -> HistoricalFeatureRow:
    # The reference implementation returns deterministic placeholder values.
    # Replace this with real point-in-time feature retrieval in production.
    seed = sum(ord(char) for char in customer_id) % 100
    return HistoricalFeatureRow(
        customer_id=customer_id,
        avg_amount_30d=40.0 + seed,
        std_amount_30d=10.0 + (seed / 5),
        txn_count_30d=10 + seed,
        chargeback_ratio_90d=round(seed / 500, 4),
        card_age_days=30 + seed * 3,
        amount_velocity_ratio_30d=round((40.0 + seed) / max((10 + seed), 1), 4),
    )


def _empty_velocity_features() -> dict[str, float]:
    return {
        "txn_count_1m": 0.0,
        "txn_count_5m": 0.0,
        "txn_count_60m": 0.0,
        "amount_sum_1m": 0.0,
        "amount_sum_5m": 0.0,
        "amount_sum_60m": 0.0,
    }


def _lookup_from_csv(path: Path, customer_id: str) -> HistoricalFeatureRow:
    if path.exists():
        dataframe = pd.read_csv(path)
        match = dataframe[dataframe["customer_id"] == customer_id]
        if not match.empty:
            return HistoricalFeatureRow(**match.iloc[0].to_dict())
    return _default_historical_features(customer_id)
