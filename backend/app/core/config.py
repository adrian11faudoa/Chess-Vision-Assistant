"""
Application settings loaded from environment variables.
All secrets come from .env — never hardcoded.
"""
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── App ──────────────────────────────────────────────────────
    app_env: str = "development"
    app_secret_key: str = "dev-secret-key"
    api_v1_prefix: str = "/api/v1"
    allowed_origins: List[str] = ["http://localhost:3000"]

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_origins(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",")]
        return v

    # ── Database ─────────────────────────────────────────────────
    database_url: str = "postgresql+asyncpg://chess:chess@localhost:5432/chess_vision"
    database_pool_size: int = 10
    database_max_overflow: int = 20

    # ── Redis ────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # ── S3 ───────────────────────────────────────────────────────
    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_bucket_images: str = "chess-images"
    s3_bucket_models: str = "chess-models"
    s3_region: str = "us-east-1"

    # ── Stockfish ─────────────────────────────────────────────────
    stockfish_path: str = "/usr/local/bin/stockfish"
    stockfish_depth: int = 20
    stockfish_multipv: int = 5
    stockfish_threads: int = 4
    stockfish_hash_mb: int = 256

    # ── YOLOv8 ───────────────────────────────────────────────────
    yolo_model_path: str = "/app/models/chess_yolov8.pt"
    yolo_confidence: float = 0.35
    yolo_iou: float = 0.45
    yolo_device: str = "auto"

    # ── Rate limits ───────────────────────────────────────────────
    rate_limit_analysis: str = "10/minute"
    rate_limit_upload: str = "30/minute"

    # ── Observability ────────────────────────────────────────────
    sentry_dsn: str = ""
    prometheus_enabled: bool = True

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def models_dir(self) -> Path:
        return Path(self.yolo_model_path).parent


@lru_cache
def get_settings() -> Settings:
    return Settings()
