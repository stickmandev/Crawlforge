"""Proxy domain models. Public views never include secrets."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from crawlforge.persistence.models import ProxyStatus

ALLOWED_PROXY_SCHEMES = frozenset({"http", "https", "socks5", "socks5h"})


class SelectionStrategy(enum.StrEnum):
    HIGHEST_SCORE = "highest_score"
    ROUND_ROBIN = "round_robin"
    FIRST_AVAILABLE = "first_available"


class ProxyCredentials(BaseModel):
    """Sensitive proxy credentials — never serialize into API responses."""

    username: str | None = None
    password: str | None = None

    def is_empty(self) -> bool:
        return not self.username and not self.password


class ProxyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    scheme: Literal["http", "https", "socks5", "socks5h"] = "http"
    host: str = Field(min_length=1, max_length=255)
    port: int = Field(ge=1, le=65535)
    enabled: bool = True
    credentials: ProxyCredentials | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            msg = "name must not be blank"
            raise ValueError(msg)
        return cleaned

    @field_validator("host")
    @classmethod
    def strip_host(cls, value: str) -> str:
        return value.strip()


class ProxyRecord(BaseModel):
    """Internal proxy record including credential reference (not the secret itself)."""

    id: uuid.UUID
    name: str
    scheme: str
    host: str
    port: int
    credential_reference: str | None = None
    enabled: bool = True
    status: ProxyStatus = ProxyStatus.UNKNOWN
    health_score: float = 0.0
    consecutive_failures: int = 0
    created_at: datetime
    updated_at: datetime


class ProxyPublic(BaseModel):
    """Safe proxy representation for APIs and logs."""

    id: uuid.UUID
    name: str
    scheme: str
    host: str
    port: int
    has_credentials: bool
    enabled: bool
    status: ProxyStatus
    health_score: float
    consecutive_failures: int
    created_at: datetime
    updated_at: datetime


class HealthCheckRecord(BaseModel):
    id: uuid.UUID
    proxy_id: uuid.UUID
    checked_at: datetime
    success: bool
    latency_ms: float | None = None
    failure_category: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class HealthScoreBreakdown(BaseModel):
    """Transparent health score components."""

    score: float
    success_rate: float
    latency_score: float
    sample_size: int
    consecutive_failures: int
    status: ProxyStatus
    formula: str = (
        "score = success_rate * success_weight + latency_score * latency_weight; "
        "latency_score = max(0, 1 - avg_latency_ms / latency_budget_ms)"
    )


def to_public(record: ProxyRecord) -> ProxyPublic:
    return ProxyPublic(
        id=record.id,
        name=record.name,
        scheme=record.scheme,
        host=record.host,
        port=record.port,
        has_credentials=record.credential_reference is not None,
        enabled=record.enabled,
        status=record.status,
        health_score=record.health_score,
        consecutive_failures=record.consecutive_failures,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )
