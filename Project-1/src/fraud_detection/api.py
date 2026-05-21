from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from fraud_detection.config import load_config
from fraud_detection.scoring import FraudScoringService
from fraud_detection.schemas import FraudDecision, TransactionEvent
from fraud_detection.serving import build_serving_adapters
from fraud_detection.tool_catalog import active_tools, supported_tools


CONFIG_PATH = "configs/platform.example.yaml"


@asynccontextmanager
async def lifespan(app: FastAPI):
    config = load_config(CONFIG_PATH)
    app.state.service = FraudScoringService(config)
    app.state.serving_adapters = build_serving_adapters(config.serving)
    yield


app = FastAPI(title="Real-Time Fraud Detection API", version="0.1.0", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/config")
def config_summary() -> dict[str, str | bool]:
    config = app.state.service.config
    summary = active_tools(config)
    summary["project"] = config.project.name
    summary["environment"] = config.project.environment
    return summary


@app.get("/tools")
def tools() -> dict[str, dict[str, list[str]] | dict[str, str | bool]]:
    return {
        "supported": supported_tools(),
        "active": active_tools(app.state.service.config),
    }


@app.get("/serving")
def serving() -> dict[str, dict[str, str | bool | int]]:
    return {
        name: adapter.describe()
        for name, adapter in app.state.serving_adapters.items()
    }


@app.post("/score", response_model=FraudDecision)
def score(event: TransactionEvent) -> FraudDecision:
    return app.state.service.score_transaction(event)


@app.get("/drift")
def drift() -> dict[str, str]:
    return {"report": app.state.service.monitoring.build_drift_report()}
