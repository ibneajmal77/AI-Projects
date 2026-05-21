from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from json import dumps, loads

try:
    import boto3
except Exception:  # pragma: no cover
    boto3 = None

try:
    from azure.eventhub import EventData, EventHubConsumerClient, EventHubProducerClient
except Exception:  # pragma: no cover
    EventData = None
    EventHubConsumerClient = None
    EventHubProducerClient = None

try:
    from kafka import KafkaConsumer, KafkaProducer
except Exception:  # pragma: no cover
    KafkaConsumer = None
    KafkaProducer = None

from fraud_detection.config import IngestionConfig
from fraud_detection.schemas import TransactionEvent


class IngestionProvider(ABC):
    """Unified adapter for streaming systems used in production deployments."""

    @abstractmethod
    def publish(self, event: TransactionEvent) -> None:
        raise NotImplementedError

    @abstractmethod
    def consume(self) -> Iterable[TransactionEvent]:
        raise NotImplementedError


class KafkaIngestionProvider(IngestionProvider):
    def __init__(self, config: IngestionConfig) -> None:
        self.config = config.kafka
        self.buffer: list[TransactionEvent] = []
        self.producer = self._build_producer()
        self.consumer = self._build_consumer()

    def publish(self, event: TransactionEvent) -> None:
        if self.producer is not None:
            self.producer.send(self.config.topic, event.model_dump(mode="json"))
            self.producer.flush()
            return
        self.buffer.append(event)

    def consume(self) -> Iterable[TransactionEvent]:
        if self.consumer is not None:
            messages = self.consumer.poll(timeout_ms=1000)
            for batch in messages.values():
                for message in batch:
                    yield TransactionEvent.model_validate(message.value)
            return
        while self.buffer:
            yield self.buffer.pop(0)

    def _build_producer(self):
        if KafkaProducer is None:
            return None
        try:
            return KafkaProducer(
                bootstrap_servers=self.config.bootstrap_servers,
                value_serializer=lambda value: dumps(value).encode("utf-8"),
            )
        except Exception:
            return None

    def _build_consumer(self):
        if KafkaConsumer is None:
            return None
        try:
            return KafkaConsumer(
                self.config.topic,
                bootstrap_servers=self.config.bootstrap_servers,
                group_id=self.config.consumer_group,
                value_deserializer=lambda value: loads(value.decode("utf-8")),
                consumer_timeout_ms=1000,
                auto_offset_reset="latest",
            )
        except Exception:
            return None


class KinesisIngestionProvider(IngestionProvider):
    def __init__(self, config: IngestionConfig) -> None:
        self.config = config.kinesis
        self.buffer: list[TransactionEvent] = []
        self.client = self._build_client()

    def publish(self, event: TransactionEvent) -> None:
        if self.client is not None:
            self.client.put_record(
                StreamName=self.config.stream_name,
                Data=event.model_dump_json().encode("utf-8"),
                PartitionKey=event.customer_id,
            )
            return
        self.buffer.append(event)

    def consume(self) -> Iterable[TransactionEvent]:
        if self.client is not None:
            try:
                stream = self.client.describe_stream(StreamName=self.config.stream_name)
                shard_id = stream["StreamDescription"]["Shards"][0]["ShardId"]
                iterator = self.client.get_shard_iterator(
                    StreamName=self.config.stream_name,
                    ShardId=shard_id,
                    ShardIteratorType="LATEST",
                )["ShardIterator"]
                records = self.client.get_records(ShardIterator=iterator, Limit=25)["Records"]
                for record in records:
                    yield TransactionEvent.model_validate_json(record["Data"].decode("utf-8"))
                return
            except Exception:
                pass
        while self.buffer:
            yield self.buffer.pop(0)

    def _build_client(self):
        if boto3 is None:
            return None
        try:
            return boto3.client("kinesis", region_name=self.config.region_name)
        except Exception:
            return None


class EventHubIngestionProvider(IngestionProvider):
    def __init__(self, config: IngestionConfig) -> None:
        self.config = config.event_hub
        self.buffer: list[TransactionEvent] = []
        self.producer = self._build_producer()

    def publish(self, event: TransactionEvent) -> None:
        if self.producer is not None and EventData is not None:
            batch = self.producer.create_batch()
            batch.add(EventData(event.model_dump_json()))
            self.producer.send_batch(batch)
            return
        self.buffer.append(event)

    def consume(self) -> Iterable[TransactionEvent]:
        while self.buffer:
            yield self.buffer.pop(0)

    def _build_producer(self):
        if EventHubProducerClient is None:
            return None
        try:
            return EventHubProducerClient.from_connection_string(
                conn_str=self.config.connection_str,
                eventhub_name=self.config.eventhub_name,
            )
        except Exception:
            return None


def build_ingestion_provider(config: IngestionConfig) -> IngestionProvider:
    providers: dict[str, type[IngestionProvider]] = {
        "kafka": KafkaIngestionProvider,
        "kinesis": KinesisIngestionProvider,
        "event_hub": EventHubIngestionProvider,
    }
    return providers[config.provider](config)
