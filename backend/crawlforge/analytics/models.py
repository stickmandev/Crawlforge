"""Analytics summary models with documented aggregation metadata."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AggregationMeta(BaseModel):
    """Documents how a summary was computed."""

    window_start: datetime
    window_end: datetime
    aggregation_method: str
    missing_data_policy: str
    notes: list[str] = Field(default_factory=list)


class JobSummary(BaseModel):
    total_jobs: int
    by_status: dict[str, int]
    success_count: int
    failure_count: int
    cancelled_count: int
    average_attempts: float | None
    average_duration_ms: float | None
    p95_duration_ms: float | None
    meta: AggregationMeta


class RequestSummary(BaseModel):
    total_requests: int
    success_count: int
    failure_count: int
    average_duration_ms: float | None
    p95_duration_ms: float | None
    meta: AggregationMeta


class DiagnosticSummary(BaseModel):
    total_diagnostics: int
    by_category: dict[str, int]
    rate_limit_signals: int
    challenge_signals: int
    access_denied_signals: int
    meta: AggregationMeta


class ProxySummary(BaseModel):
    total_proxies: int
    by_status: dict[str, int]
    enabled_count: int
    average_health_score: float | None
    meta: AggregationMeta


class OperationsOverview(BaseModel):
    jobs: JobSummary
    requests: RequestSummary
    diagnostics: DiagnosticSummary
    proxies: ProxySummary
    generated_at: datetime
    facts_vs_estimates: dict[str, Any] = Field(
        default_factory=lambda: {
            "measured_facts": [
                "job statuses",
                "request event counts",
                "diagnostic categories recorded",
                "proxy enabled/status fields",
            ],
            "derived_estimates": [
                "average/p95 durations",
                "average proxy health score",
                "diagnostic confidence scores",
            ],
        }
    )


PERCENTILE_MIN_SAMPLES = 5
