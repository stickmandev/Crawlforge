"""Validated application settings loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for CrawlForge."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="CrawlForge", alias="APP_NAME")
    app_env: Literal["development", "test", "staging", "production"] = Field(
        default="development",
        alias="APP_ENV",
    )
    app_host: str = Field(default="127.0.0.1", alias="APP_HOST")
    app_port: int = Field(default=8787, alias="APP_PORT", ge=1, le=65535)

    database_url: str = Field(
        default="postgresql+asyncpg://crawlforge:crawlforge@localhost:15432/crawlforge",
        alias="DATABASE_URL",
    )
    database_url_sync: str = Field(
        default="postgresql://crawlforge:crawlforge@localhost:15432/crawlforge",
        alias="DATABASE_URL_SYNC",
    )
    redis_url: str = Field(default="redis://localhost:16379/0", alias="REDIS_URL")

    default_request_timeout_seconds: float = Field(
        default=20.0,
        alias="DEFAULT_REQUEST_TIMEOUT_SECONDS",
        gt=0,
    )
    default_max_concurrency: int = Field(default=3, alias="DEFAULT_MAX_CONCURRENCY", ge=1)
    default_max_retries: int = Field(default=2, alias="DEFAULT_MAX_RETRIES", ge=0)

    retry_base_delay_seconds: float = Field(default=0.5, alias="RETRY_BASE_DELAY_SECONDS", gt=0)
    retry_max_delay_seconds: float = Field(default=30.0, alias="RETRY_MAX_DELAY_SECONDS", gt=0)
    retry_jitter_ratio: float = Field(default=0.2, alias="RETRY_JITTER_RATIO", ge=0, le=1)

    domain_max_concurrency: int = Field(default=2, alias="DOMAIN_MAX_CONCURRENCY", ge=1)
    domain_min_interval_seconds: float = Field(
        default=0.0,
        alias="DOMAIN_MIN_INTERVAL_SECONDS",
        ge=0,
    )

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO",
        alias="LOG_LEVEL",
    )
    log_json: bool = Field(default=False, alias="LOG_JSON")

    allow_private_networks: bool = Field(
        default=False,
        alias="ALLOW_PRIVATE_NETWORKS",
        description=(
            "When true, scrape targets may resolve to loopback/private addresses. "
            "Keep false in production to reduce SSRF risk."
        ),
    )
    max_redirects: int = Field(
        default=5,
        alias="MAX_REDIRECTS",
        ge=0,
        le=20,
        description="Maximum redirect hops; each hop is re-validated against SSRF rules.",
    )

    api_key: str | None = Field(
        default=None,
        alias="API_KEY",
        description="Optional shared API key. When set, require X-API-Key on /api/v1 routes.",
    )
    cors_origins: str = Field(
        default="http://localhost:3737",
        alias="CORS_ORIGINS",
        description="Comma-separated allowed CORS origins for the dashboard.",
    )

    # Proxy pool
    proxies_enabled: bool = Field(default=True, alias="PROXIES_ENABLED")
    proxy_selection_strategy: Literal["highest_score", "round_robin", "first_available"] = Field(
        default="highest_score",
        alias="PROXY_SELECTION_STRATEGY",
    )
    proxy_health_probe_url: str = Field(
        default="https://example.com/",
        alias="PROXY_HEALTH_PROBE_URL",
    )
    proxy_health_timeout_seconds: float = Field(
        default=5.0,
        alias="PROXY_HEALTH_TIMEOUT_SECONDS",
        gt=0,
    )
    proxy_score_success_weight: float = Field(
        default=0.7,
        alias="PROXY_SCORE_SUCCESS_WEIGHT",
        ge=0,
        le=1,
    )
    proxy_score_latency_weight: float = Field(
        default=0.3,
        alias="PROXY_SCORE_LATENCY_WEIGHT",
        ge=0,
        le=1,
    )
    proxy_latency_budget_ms: float = Field(
        default=2000.0,
        alias="PROXY_LATENCY_BUDGET_MS",
        gt=0,
    )
    proxy_healthy_threshold: float = Field(default=0.8, alias="PROXY_HEALTHY_THRESHOLD", ge=0, le=1)
    proxy_degraded_threshold: float = Field(
        default=0.5,
        alias="PROXY_DEGRADED_THRESHOLD",
        ge=0,
        le=1,
    )
    proxy_quarantine_failures: int = Field(
        default=3,
        alias="PROXY_QUARANTINE_FAILURES",
        ge=1,
    )
    proxy_quarantine_score: float = Field(
        default=0.25,
        alias="PROXY_QUARANTINE_SCORE",
        ge=0,
        le=1,
    )

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not value.startswith(("postgresql", "sqlite")):
            msg = "DATABASE_URL must use postgresql or sqlite"
            raise ValueError(msg)
        return value

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def is_test(self) -> bool:
        return self.app_env == "test"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()


def clear_settings_cache() -> None:
    """Clear the settings cache (useful in tests)."""
    get_settings.cache_clear()
