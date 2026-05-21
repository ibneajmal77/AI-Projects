from __future__ import annotations

import uvicorn

from fraud_detection.api import CONFIG_PATH, app
from fraud_detection.config import load_config


def run() -> None:
    config = load_config(CONFIG_PATH)
    uvicorn.run(app, host=config.serving.api_host, port=config.serving.api_port)


if __name__ == "__main__":
    run()
