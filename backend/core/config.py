"""
Application configuration using Pydantic Settings.
All values read from environment variables / .env file.
"""
from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import AnyHttpUrl, field_validator


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8-sig",
        case_sensitive=False,
        extra="ignore",
    )

    # ── App ───────────────────────────────────────────────────────
    app_name: str = "DataMind AI"
    environment: str = "development"
    debug: bool = False
    log_level: str = "info"

    # ── Database ──────────────────────────────────────────────────
    database_url: str
    db_pool_size: int = 10
    db_max_overflow: int = 20

    # ── Auth ──────────────────────────────────────────────────────
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7
    initial_admin_email: str = "admin@datamind.local"
    initial_admin_password: str = "Admin@123!"
    initial_admin_full_name: str = "DataMind Admin"

    # ── MinIO ─────────────────────────────────────────────────────
    minio_url: str = "http://minio:9000"
    minio_access_key: str = "datamind-admin"
    minio_secret_key: str
    minio_bucket_datasets: str = "datasets"
    minio_bucket_reports: str = "reports"
    minio_secure: bool = False

    # ── Ollama ────────────────────────────────────────────────────
    ollama_host: str = "http://ollama:11434"
    ollama_model_main: str = "llama3.1:8b"
    ollama_model_code: str = "qwen2.5-coder:7b"
    ollama_timeout: int = 300

    # ── Upload ────────────────────────────────────────────────────
    max_upload_size_mb: int = 500
    allowed_extensions: List[str] = ["csv", "xlsx", "xls", "json", "parquet"]

    # ── CORS ──────────────────────────────────────────────────────
    allowed_origins: str = "http://localhost,https://localhost,http://localhost:3000"

    @property
    def allowed_origins_list(self) -> List[str]:
        return [o.strip() for o in self.allowed_origins.split(",")]

    @property
    def is_development(self) -> bool:
        return self.environment == "development"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
