from functools import lru_cache
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True, extra="ignore")

    # App
    APP_NAME: str = "AI Document Intelligence Pipeline"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: Literal["development", "staging", "production"] = "production"

    # Security
    SECRET_KEY: str = "change-me"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Webhook signature secrets (HMAC-SHA256)
    AZURE_WEBHOOK_SECRET: str = ""
    AWS_WEBHOOK_SECRET: str = ""

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://user:password@localhost:5432/docai"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_TIMEOUT: int = 30

    # Redis / Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"
    CELERY_CONCURRENCY: int = 4

    # OpenAI
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o"
    OPENAI_MAX_TOKENS: int = 4096
    OPENAI_TEMPERATURE: float = 0.0

    # Azure Document Intelligence
    AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT: str = ""
    AZURE_DOCUMENT_INTELLIGENCE_KEY: str = ""

    # Azure Blob Storage
    AZURE_STORAGE_CONNECTION_STRING: str = ""
    AZURE_STORAGE_CONTAINER: str = "documents"

    # Azure Service Bus
    AZURE_SERVICE_BUS_CONNECTION_STRING: str = ""
    AZURE_SERVICE_BUS_QUEUE: str = "document-jobs"

    # AWS
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    AWS_REGION: str = "us-east-1"
    AWS_S3_BUCKET: str = ""
    AWS_SQS_QUEUE_URL: str = ""

    # Processing
    MAX_FILE_SIZE_MB: int = 50
    MAX_PAGES_PER_CHUNK: int = 15
    CHUNK_OVERLAP_PAGES: int = 1
    CONFIDENCE_THRESHOLD: float = 0.70
    MAX_EXTRACTION_RETRIES: int = 3
    MAX_WORKER_RETRIES: int = 3

    # PII
    PRESIDIO_ENABLED: bool = True
    PII_ENTITIES: str = "PERSON,EMAIL_ADDRESS,PHONE_NUMBER,IBAN_CODE,CREDIT_CARD,NRP,LOCATION,DATE_TIME,IP_ADDRESS,US_SSN,US_PASSPORT,MEDICAL_LICENSE"

    # Monitoring
    OTEL_EXPORTER_OTLP_ENDPOINT: str = "http://localhost:4317"
    OTEL_SERVICE_NAME: str = "docai-pipeline"
    METRICS_ENABLED: bool = True
    COST_ALERT_THRESHOLD_USD: float = 100.0

    # Human Review
    REVIEW_SLA_HOURS: int = 24
    LOW_CONFIDENCE_THRESHOLD: float = 0.70

    # Alerts
    EXTRACTION_SUCCESS_RATE_ALERT_THRESHOLD: float = 0.95
    ALERT_EMAIL: str = ""
    SLACK_WEBHOOK_URL: str = ""

    # Derived
    @property
    def pii_entities_list(self) -> list[str]:
        return [e.strip() for e in self.PII_ENTITIES.split(",") if e.strip()]

    @property
    def max_file_size_bytes(self) -> int:
        return self.MAX_FILE_SIZE_MB * 1024 * 1024

    @property
    def supported_mime_types(self) -> set[str]:
        return {
            "application/pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "image/png",
            "image/jpeg",
            "image/tiff",
            "text/html",
            "message/rfc822",
        }

    @field_validator("CONFIDENCE_THRESHOLD", "LOW_CONFIDENCE_THRESHOLD")
    @classmethod
    def validate_threshold(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("Threshold must be between 0.0 and 1.0")
        return v

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        insecure_defaults = {"change-me", "secret", "dev", "development", ""}
        if self.ENVIRONMENT == "production" and self.SECRET_KEY in insecure_defaults:
            raise ValueError(
                "SECRET_KEY must be changed from its default value in production. "
                "Generate one with: openssl rand -hex 32"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
