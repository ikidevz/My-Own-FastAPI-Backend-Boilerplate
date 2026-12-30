from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore",
        secrets_dir="/run/secrets" if Path("/run/secrets").is_dir() else None)
    app_name: str = "backend"
    debug: bool = False
    log_level: str = "INFO"
    database_url: str = "sqlite:///./app.db"
    redis_url: str = "redis://localhost:6379/0"
    multi_tenant: bool = True
    api_key_max_days: int = 365
    audit_retention_days: int = 365  # 0 keeps forever, here and below
    event_retention_days: int = 30
    token_retention_days: int = 7
    jwt_secret: SecretStr = Field(min_length=32)
    webhook_key: SecretStr = Field(min_length=32)
    rate_limit: int = 120  # all API routes, per minute per IP
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_pool_timeout: int = 30
    db_statement_timeout_ms: int = 30_000
    db_slow_query_ms: int = 200
    uploads_enabled: bool = False
    upload_backend: Literal["local", "s3", "gcs", "azure"] = "local"
    upload_bucket: str = ""  # S3 or GCS bucket, or Azure container
    s3_endpoint_url: str = ""
    s3_region: str = ""
    azure_account_url: str = ""
    azure_connection_string: SecretStr = SecretStr("")
    upload_dir: str = "./uploads"
    max_upload_bytes: int = 5_000_000
    request_timeout_seconds: float = 30
    admin_email: str = ""  # platform admin, once that address is verified
    metrics_token: SecretStr = SecretStr("")  # empty turns /metrics off
    max_concurrency: int = 100
    access_ttl: int = 900
    refresh_ttl: int = 1_209_600
    require_verified_email: bool = True
    max_failed_logins: int = 5
    lockout_seconds: int = 900
    mail_command: str = ""
    mail_from: str = "no-reply@example.com"
    cors_origins: list[str] = []
    max_body_bytes: int = 1_000_000
    auth_rate_limit: int = 10  # login and account routes, per minute per IP

@lru_cache
def get_settings() -> Settings:
    return Settings()
