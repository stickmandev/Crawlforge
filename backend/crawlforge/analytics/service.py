"""Operational analytics aggregations."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta

from crawlforge.analytics.models import (
    PERCENTILE_MIN_SAMPLES,
    AggregationMeta,
    DiagnosticSummary,
    JobSummary,
    OperationsOverview,
    ProxySummary,
    RequestSummary,
)
from crawlforge.detection.models import DiagnosticCategory
from crawlforge.detection.store import DiagnosticStore
from crawlforge.orchestration.store import JobStore
from crawlforge.persistence.models import JobStatus
from crawlforge.proxies.manager import ProxyManager


def _percentile(sorted_values: list[float], pct: float) -> float | None:
    if len(sorted_values) < PERCENTILE_MIN_SAMPLES:
        return None
    if not sorted_values:
        return None
    rank = (len(sorted_values) - 1) * pct
    low = int(rank)
    high = min(low + 1, len(sorted_values) - 1)
    weight = rank - low
    return sorted_values[low] * (1 - weight) + sorted_values[high] * weight


def _avg(values: list[float]) -> float | None:
    if not values:
        return None
    return round(sum(values) / len(values), 3)


class AnalyticsService:
    """Compute summaries over an explicit time window."""

    def __init__(
        self,
        *,
        job_store: JobStore,
        diagnostic_store: DiagnosticStore,
        proxy_manager: ProxyManager | None = None,
    ) -> None:
        self.job_store = job_store
        self.diagnostic_store = diagnostic_store
        self.proxy_manager = proxy_manager

    def overview(
        self,
        *,
        window_hours: float = 24.0,
        now: datetime | None = None,
    ) -> OperationsOverview:
        end = now or datetime.now(UTC)
        start = end - timedelta(hours=window_hours)
        return OperationsOverview(
            jobs=self.job_summary(window_start=start, window_end=end),
            requests=self.request_summary(window_start=start, window_end=end),
            diagnostics=self.diagnostic_summary(window_start=start, window_end=end),
            proxies=self.proxy_summary(window_start=start, window_end=end),
            generated_at=end,
        )

    def job_summary(
        self,
        *,
        window_start: datetime,
        window_end: datetime,
    ) -> JobSummary:
        jobs = [
            j for j in self.job_store.list_public() if window_start <= j.created_at <= window_end
        ]
        by_status = Counter(j.status.value for j in jobs)
        durations: list[float] = []
        attempts: list[float] = []
        for job in jobs:
            attempts.append(float(job.attempt_count))
            if job.started_at and job.completed_at:
                durations.append((job.completed_at - job.started_at).total_seconds() * 1000)

        durations_sorted = sorted(durations)
        meta = AggregationMeta(
            window_start=window_start,
            window_end=window_end,
            aggregation_method=(
                "count/average over jobs created in window; duration from started_at/completed_at"
            ),
            missing_data_policy=(
                "Jobs without both started_at and completed_at are excluded from duration stats; "
                f"p95 requires at least {PERCENTILE_MIN_SAMPLES} duration samples else null"
            ),
        )
        return JobSummary(
            total_jobs=len(jobs),
            by_status=dict(by_status),
            success_count=by_status.get(JobStatus.SUCCEEDED.value, 0),
            failure_count=by_status.get(JobStatus.FAILED.value, 0),
            cancelled_count=by_status.get(JobStatus.CANCELLED.value, 0),
            average_attempts=_avg(attempts),
            average_duration_ms=_avg(durations),
            p95_duration_ms=(
                round(_percentile(durations_sorted, 0.95), 3)
                if _percentile(durations_sorted, 0.95) is not None
                else None
            ),
            meta=meta,
        )

    def request_summary(
        self,
        *,
        window_start: datetime,
        window_end: datetime,
    ) -> RequestSummary:
        events = []
        for job in self.job_store.list_public():
            for event in self.job_store.events_for(job.id):
                if window_start <= event.created_at <= window_end:
                    events.append(event)

        success = sum(1 for e in events if e.outcome_category == "success")
        failure = len(events) - success
        durations = [e.duration_ms for e in events if e.duration_ms is not None]
        durations_sorted = sorted(durations)
        p95 = _percentile(durations_sorted, 0.95)
        return RequestSummary(
            total_requests=len(events),
            success_count=success,
            failure_count=failure,
            average_duration_ms=_avg(durations),
            p95_duration_ms=round(p95, 3) if p95 is not None else None,
            meta=AggregationMeta(
                window_start=window_start,
                window_end=window_end,
                aggregation_method="count/average over request events created in window",
                missing_data_policy=(
                    "Events with null duration_ms are excluded from latency averages; "
                    f"p95 requires >= {PERCENTILE_MIN_SAMPLES} samples else null"
                ),
            ),
        )

    def diagnostic_summary(
        self,
        *,
        window_start: datetime,
        window_end: datetime,
    ) -> DiagnosticSummary:
        events = self.diagnostic_store.recent(since=window_start, until=window_end)
        by_category = Counter(e.category.value for e in events)
        return DiagnosticSummary(
            total_diagnostics=len(events),
            by_category=dict(by_category),
            rate_limit_signals=by_category.get(DiagnosticCategory.RATE_LIMITED.value, 0),
            challenge_signals=by_category.get(DiagnosticCategory.CHALLENGE_SUSPECTED.value, 0),
            access_denied_signals=by_category.get(DiagnosticCategory.ACCESS_DENIED.value, 0),
            meta=AggregationMeta(
                window_start=window_start,
                window_end=window_end,
                aggregation_method="count diagnostic events created in window by category",
                missing_data_policy=(
                    "Diagnostics outside the window are ignored; confidence is not re-weighted"
                ),
                notes=[
                    "Categories are signals based on status codes/markers, not definitive proof.",
                ],
            ),
        )

    def proxy_summary(
        self,
        *,
        window_start: datetime,
        window_end: datetime,
    ) -> ProxySummary:
        proxies = self.proxy_manager.list_proxies() if self.proxy_manager else []
        by_status = Counter(p.status.value for p in proxies)
        scores = [p.health_score for p in proxies]
        return ProxySummary(
            total_proxies=len(proxies),
            by_status=dict(by_status),
            enabled_count=sum(1 for p in proxies if p.enabled),
            average_health_score=_avg(scores),
            meta=AggregationMeta(
                window_start=window_start,
                window_end=window_end,
                aggregation_method=(
                    "snapshot of current proxy registry; health_score is derived from recent checks"
                ),
                missing_data_policy=(
                    "Proxy list is a point-in-time snapshot (not filtered by created_at); "
                    "average_health_score is null when no proxies exist"
                ),
                notes=[
                    "Proxy health_score is a derived estimate; status/enabled are measured fields.",
                ],
            ),
        )
