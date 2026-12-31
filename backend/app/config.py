from functools import lru_cache
from typing import Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SYSGEC API"
    app_env: str = "development"
    incoming_number_prefix: str = Field(default="ARR", pattern=r"^[A-Z]{2,8}$")
    outgoing_number_prefix: str = Field(default="DEP", pattern=r"^[A-Z]{2,8}$")
    database_url: str = "sqlite+aiosqlite:///./sysgec.db"
    oidc_issuer_url: str = ""
    oidc_jwks_url: str = ""
    oidc_audience: str = "sysgec-api"
    oidc_provisioning_client_id: str = "sysgec-frontend"
    oidc_keycloak_internal_url: str = ""
    oidc_lifecycle_client_id: str = "sysgec-api"
    oidc_lifecycle_client_secret: SecretStr | None = None
    oidc_required: bool = True
    frontend_origin: str = "http://localhost:3000"
    log_level: str = "INFO"
    storage_endpoint_url: str | None = None
    storage_bucket: str = "sysgec-documents"
    storage_region: str = "us-east-1"
    storage_access_key: str | None = None
    storage_secret_key: str | None = None
    storage_presign_seconds: int = 300
    max_upload_bytes: int = 10 * 1024 * 1024
    clamav_enabled: bool = False
    clamav_host: str = "antivirus"
    clamav_port: int = 3310
    redis_url: str = "redis://redis:6379/0"
    celery_enabled: bool = False
    ocr_languages: str = "fra+ara"
    smtp_enabled: bool = False
    smtp_host: str = "localhost"
    smtp_port: int = 25
    smtp_from: str = "sysgec@example.test"
    allowed_hosts: str = "localhost,127.0.0.1,test"
    cors_origins: str = ""
    rate_limit_enabled: bool = False
    rate_limit_per_minute: int = 120
    metrics_enabled: bool = True
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def distinct_number_prefixes(self) -> Self:
        if self.incoming_number_prefix == self.outgoing_number_prefix:
            raise ValueError("Les préfixes arrivée et départ doivent être distincts")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
