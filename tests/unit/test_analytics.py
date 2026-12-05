"""Unit tests for analytics aggregations and documented metadata."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from crawlforge.analytics import AnalyticsService
from crawlforge.core.config import Settings
from crawlforge.detection import DiagnosticCategory, DiagnosticEventRecord, DiagnosticStore
from crawlforge.orchestration.models import JobCreate, RequestEventRecord
from crawlforge.orchestration.store import JobStore
from crawlforge.persistence.models import JobStatus
from crawlforge.proxies import ProxyCreate, ProxyManager


def test_overview_counts_and_documents_window() -> None:
    store = JobStore()
    diagnostics = DiagnosticStore()
    proxies = ProxyManager(settings=Settings(APP_ENV="test", PROXIES_ENABLED=True))
    proxies.add_proxy(ProxyCreate(name="p1", host="1.1.1.1", port=8080))

    job = store.create(
        JobCreate(name="j1", target_url="https://example.com"),
        default_retry={
            "max_retries": 1,
            "base_delay_seconds": 0.1,
            "max_delay_seconds": 1,
            "jitter_ratio": 0,
        },
    )
    now = datetime.now(UTC)
    store.mark_status(
        job.id,
        JobStatus.SUCCEEDED,
        started_at=now - timedelta(milliseconds=40),
        completed_at=now,
        attempt_count=1,
    )
    store.add_event(
        RequestEventRecord(
            id=uuid.uuid4(),
            job_id=job.id,
            requested_url=job.target_url,
            status_code=200,
            outcome_category="success",
            duration_ms=40,
            created_at=now,
        )
    )
    diagnostics.add(
        DiagnosticEventRecord(
            id=uuid.uuid4(),
            job_id=job.id,
            category=DiagnosticCategory.RATE_LIMITED,
            confidence=0.9,
            evidence_summary="429",
            suggested_next_step="slow down",
            created_at=now,
        )
    )

    analytics = AnalyticsService(
        job_store=store,
        diagnostic_store=diagnostics,
        proxy_manager=proxies,
    )
    overview = analytics.overview(window_hours=1, now=now + timedelta(seconds=1))

    assert overview.jobs.total_jobs == 1
    assert overview.jobs.success_count == 1
    assert overview.requests.total_requests == 1
    assert overview.diagnostics.rate_limit_signals == 1
    assert overview.proxies.total_proxies == 1
    assert overview.jobs.meta.window_start < overview.jobs.meta.window_end
    assert "missing_data_policy" in overview.jobs.meta.model_dump()
    assert "derived_estimates" in overview.facts_vs_estimates


def test_percentile_null_without_enough_samples() -> None:
    store = JobStore()
    diagnostics = DiagnosticStore()
    analytics = AnalyticsService(job_store=store, diagnostic_store=diagnostics)
    now = datetime.now(UTC)
    for i in range(3):
        job = store.create(
            JobCreate(name=f"j{i}", target_url="https://example.com"),
            default_retry={
                "max_retries": 0,
                "base_delay_seconds": 0.1,
                "max_delay_seconds": 1,
                "jitter_ratio": 0,
            },
        )
        store.add_event(
            RequestEventRecord(
                id=uuid.uuid4(),
                job_id=job.id,
                requested_url=job.target_url,
                outcome_category="success",
                duration_ms=10 + i,
                created_at=now,
            )
        )
    summary = analytics.request_summary(
        window_start=now - timedelta(hours=1),
        window_end=now + timedelta(hours=1),
    )
    assert summary.total_requests == 3
    assert summary.average_duration_ms is not None
    assert summary.p95_duration_ms is None
