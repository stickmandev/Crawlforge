"""Job orchestration domain models."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from crawlforge.persistence.models import JobEngine, JobStatus
from crawlforge.scraping.models import ExtractionConfig, OutcomeCategory


class RetryPolicy(BaseModel):
    """Bounded retry configuration with exponential backoff + jitter."""

    max_retries: int = Field(default=2, ge=0, le=20)
    base_delay_seconds: float = Field(default=0.5, gt=0)
    max_delay_seconds: float = Field(default=30.0, gt=0)
    jitter_ratio: float = Field(default=0.2, ge=0, le=1)

    @field_validator("max_delay_seconds")
    @classmethod
    def max_ge_base(cls, value: float, info: Any) -> float:
        base = info.data.get("base_delay_seconds")
        if base is not None and value < base:
            msg = "max_delay_seconds must be >= base_delay_seconds"
            raise ValueError(msg)
        return value


class DomainPolicy(BaseModel):
    """Per-domain request controls."""

    max_concurrency: int = Field(default=2, ge=1)
    min_interval_seconds: float = Field(default=0.0, ge=0)


class JobCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    target_url: str = Field(min_length=1)
    engine: Literal["http", "browser"] = "http"
    headers: dict[str, str] = Field(default_factory=dict)
    timeout_seconds: float | None = Field(default=None, gt=0)
    extraction: ExtractionConfig | None = None
    retry_policy: RetryPolicy | None = None
    idempotency_key: str | None = Field(default=None, max_length=255)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("name", "target_url")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            msg = "value must not be blank"
            raise ValueError(msg)
        return cleaned


class JobRecord(BaseModel):
    id: uuid.UUID
    name: str
    target_url: str
    engine: JobEngine
    status: JobStatus = JobStatus.PENDING
    configuration: dict[str, Any] = Field(default_factory=dict)
    attempt_count: int = 0
    error_summary: str | None = None
    idempotency_key: str | None = None
    result_outcome: OutcomeCategory | None = None
    result_status_code: int | None = None
    result_extracted: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled: bool = False


class JobPublic(BaseModel):
    id: uuid.UUID
    name: str
    target_url: str
    engine: JobEngine
    status: JobStatus
    attempt_count: int
    error_summary: str | None = None
    result_outcome: OutcomeCategory | None = None
    result_status_code: int | None = None
    result_extracted: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None


class RequestEventRecord(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    proxy_id: uuid.UUID | None = None
    requested_url: str
    status_code: int | None = None
    outcome_category: str
    duration_ms: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


TERMINAL_STATUSES = frozenset(
    {
        JobStatus.SUCCEEDED,
        JobStatus.FAILED,
        JobStatus.CANCELLED,
    }
)


def to_public(record: JobRecord) -> JobPublic:
    return JobPublic(
        id=record.id,
        name=record.name,
        target_url=record.target_url,
        engine=record.engine,
        status=record.status,
        attempt_count=record.attempt_count,
        error_summary=record.error_summary,
        result_outcome=record.result_outcome,
        result_status_code=record.result_status_code,
        result_extracted=record.result_extracted,
        created_at=record.created_at,
        started_at=record.started_at,
        completed_at=record.completed_at,
    )
