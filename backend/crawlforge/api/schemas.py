"""API request/response schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from crawlforge.orchestration.models import RetryPolicy
from crawlforge.scraping.models import ExtractionConfig


class JobCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    target_url: str = Field(min_length=1)
    engine: Literal["http", "browser"] = "http"
    headers: dict[str, str] = Field(default_factory=dict)
    timeout_seconds: float | None = Field(default=None, gt=0)
    extraction: ExtractionConfig | None = None
    retry_policy: RetryPolicy | None = None
    idempotency_key: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    start: bool = Field(
        default=False,
        description="When true, enqueue the job immediately after creation.",
    )


class ProxyCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    scheme: Literal["http", "https", "socks5", "socks5h"] = "http"
    host: str = Field(min_length=1, max_length=255)
    port: int = Field(ge=1, le=65535)
    enabled: bool = True
    username: str | None = None
    password: str | None = None


class AnalyticsQuery(BaseModel):
    window_hours: float = Field(default=24.0, gt=0, le=24 * 30)
