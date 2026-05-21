from datetime import datetime

from airflow import DAG
from airflow.operators.python import PythonOperator

from fraud_detection.config import load_config
from fraud_detection.pipeline import train_and_register


def retrain() -> str:
    config = load_config("configs/platform.example.yaml")
    return train_and_register(config)


with DAG(
    dag_id="fraud_retraining_pipeline",
    start_date=datetime(2025, 1, 1),
    schedule="@daily",
    catchup=False,
    tags=["fraud", "ml", "retraining"],
) as dag:
    PythonOperator(
        task_id="train_and_register_model",
        python_callable=retrain,
    )
