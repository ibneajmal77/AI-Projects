from __future__ import annotations

import argparse
import json

from fraud_detection.config import load_config
from fraud_detection.consumer import run_stream_processor
from fraud_detection.pipeline import train_and_register


def main() -> None:
    parser = argparse.ArgumentParser(description="Fraud detection platform CLI")
    parser.add_argument("command", choices=["train", "consume", "show-config"])
    parser.add_argument("--config", default="configs/platform.example.yaml")
    args = parser.parse_args()

    config = load_config(args.config)
    if args.command == "train":
        registry_uri = train_and_register(config)
        print(registry_uri)
    elif args.command == "consume":
        print(json.dumps(run_stream_processor(args.config), indent=2))
    else:
        print(config.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
