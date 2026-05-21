from __future__ import annotations

from abc import ABC, abstractmethod

from fraud_detection.config import ServingConfig


class ServingAdapter(ABC):
    @abstractmethod
    def describe(self) -> dict[str, str | bool | int]:
        raise NotImplementedError


class FastAPIServingAdapter(ServingAdapter):
    def __init__(self, config: ServingConfig) -> None:
        self.config = config

    def describe(self) -> dict[str, str | bool | int]:
        return {
            "http_server": "fastapi",
            "host": self.config.api_host,
            "port": self.config.api_port,
            "grpc_enabled": self.config.grpc_enabled,
            "max_latency_ms": self.config.max_latency_ms,
        }


class GrpcServingAdapter(ServingAdapter):
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def describe(self) -> dict[str, str | bool]:
        return {
            "internal_rpc": "grpc",
            "enabled": self.enabled,
        }


def build_serving_adapters(config: ServingConfig) -> dict[str, ServingAdapter]:
    return {
        "http": FastAPIServingAdapter(config),
        "grpc": GrpcServingAdapter(config.grpc_enabled),
    }
