from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from urllib import request

from fraud_detection.config import AlertingConfig


class AlertChannel(ABC):
    @abstractmethod
    def notify(self, message: str) -> None:
        raise NotImplementedError


class PagerDutyChannel(AlertChannel):
    def __init__(self, routing_key: str) -> None:
        self.routing_key = routing_key

    def notify(self, message: str) -> None:
        self._send_http(message)
        _append_alert("pagerduty", message)

    def _send_http(self, message: str) -> None:
        payload = (
            '{"routing_key":"%s","event_action":"trigger","payload":{"summary":"%s","severity":"error","source":"fraud-detection"}}'
            % (self.routing_key, message.replace('"', "'"))
        ).encode("utf-8")
        try:
            request.urlopen(
                request.Request(
                    "https://events.pagerduty.com/v2/enqueue",
                    data=payload,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                ),
                timeout=5,
            )
        except Exception:
            pass


class OpsGenieChannel(AlertChannel):
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def notify(self, message: str) -> None:
        self._send_http(message)
        _append_alert("opsgenie", message)

    def _send_http(self, message: str) -> None:
        payload = ('{"message":"%s","priority":"P2"}' % message.replace('"', "'")).encode("utf-8")
        try:
            request.urlopen(
                request.Request(
                    "https://api.opsgenie.com/v2/alerts",
                    data=payload,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"GenieKey {self.api_key}",
                    },
                    method="POST",
                ),
                timeout=5,
            )
        except Exception:
            pass


class SlackChannel(AlertChannel):
    def __init__(self, webhook_url: str) -> None:
        self.webhook_url = webhook_url

    def notify(self, message: str) -> None:
        self._send_http(message)
        _append_alert("slack", message)

    def _send_http(self, message: str) -> None:
        payload = ('{"text":"%s"}' % message.replace('"', "'")).encode("utf-8")
        try:
            request.urlopen(
                request.Request(
                    self.webhook_url,
                    data=payload,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                ),
                timeout=5,
            )
        except Exception:
            pass


def build_alert_channels(config: AlertingConfig) -> list[AlertChannel]:
    channels: list[AlertChannel] = []
    if config.pagerduty.routing_key:
        channels.append(PagerDutyChannel(config.pagerduty.routing_key))
    if config.opsgenie.api_key:
        channels.append(OpsGenieChannel(config.opsgenie.api_key))
    if config.slack.webhook_url:
        channels.append(SlackChannel(config.slack.webhook_url))
    return channels


def _append_alert(channel: str, message: str) -> None:
    Path("artifacts").mkdir(exist_ok=True)
    with Path("artifacts/alerts.txt").open("a", encoding="utf-8") as handle:
        handle.write(f"[{channel}] {message}\n")
