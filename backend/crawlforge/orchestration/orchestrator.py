"""Job orchestrator facade: create, start, cancel, inspect, recover."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from crawlforge.analytics.service import AnalyticsService
from crawlforge.core.config import Settings, get_settings
from crawlforge.core.exceptions import ValidationError
from crawlforge.detection.diagnostics import DiagnosticsService
from crawlforge.detection.models import DiagnosticEventRecord
from crawlforge.orchestration.domain_policy import DomainPolicy, DomainRateLimiter
from crawlforge.orchestration.models import (
    TERMINAL_STATUSES,
    JobCreate,
    JobPublic,
    RequestEventRecord,
    RetryPolicy,
    to_public,
)
from crawlforge.orchestration.queue import JobQueue
from crawlforge.orchestration.store import JobStore
from crawlforge.orchestration.worker import JobWorker
from crawlforge.persistence.models import JobStatus
from crawlforge.proxies.manager import ProxyManager
from crawlforge.scraping.http import HttpScrapeEngine
from crawlforge.scraping.protocol import ScrapeEngine


class JobOrchestrator:
    """Coordinates job lifecycle, concurrency, retries, and event capture."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        store: JobStore | None = None,
        queue: JobQueue | None = None,
        engine: ScrapeEngine | None = None,
        domain_limiter: DomainRateLimiter | None = None,
        proxy_manager: ProxyManager | None = None,
        diagnostics: DiagnosticsService | None = None,
        worker: JobWorker | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.store = store or JobStore()
        self.queue = queue or JobQueue()
        self.engine = engine or HttpScrapeEngine(settings=self.settings)
        self.domain_limiter = domain_limiter or DomainRateLimiter(
            DomainPolicy(
                max_concurrency=self.settings.domain_max_concurrency,
                min_interval_seconds=self.settings.domain_min_interval_seconds,
            )
        )
        self.proxy_manager = proxy_manager
        if worker is not None:
            self.worker = worker
            self.diagnostics = diagnostics or worker.diagnostics
        else:
            self.diagnostics = diagnostics or DiagnosticsService()
            self.worker = JobWorker(
                store=self.store,
                queue=self.queue,
                engine=self.engine,
                domain_limiter=self.domain_limiter,
                proxy_manager=self.proxy_manager,
                diagnostics=self.diagnostics,
                concurrency=self.settings.default_max_concurrency,
            )
        self.analytics = AnalyticsService(
            job_store=self.store,
            diagnostic_store=self.diagnostics.store,
            proxy_manager=self.proxy_manager,
        )
        self._started = False

    async def start(self) -> None:
        if self._started:
            return
        await self.worker.start()
        self._started = True

    async def stop(self, *, mark_interrupted: bool = True) -> None:
        if not self._started:
            if mark_interrupted:
                self.worker.mark_interrupted_jobs()
            return
        await self.worker.stop(mark_interrupted=mark_interrupted)
        self._started = False

    def create_job(self, payload: JobCreate) -> JobPublic:
        default_retry = RetryPolicy(
            max_retries=self.settings.default_max_retries,
            base_delay_seconds=self.settings.retry_base_delay_seconds,
            max_delay_seconds=self.settings.retry_max_delay_seconds,
            jitter_ratio=self.settings.retry_jitter_ratio,
        ).model_dump()
        record = self.store.create(payload, default_retry=default_retry)
        return to_public(record)

    async def start_job(self, job_id: uuid.UUID) -> JobPublic:
        record = self.store.get(job_id)
        if record.status in TERMINAL_STATUSES:
            raise ValidationError(
                f"Cannot start job in terminal state: {record.status}",
                code="INVALID_TRANSITION",
            )
        if record.status == JobStatus.RUNNING:
            return to_public(record)
        if record.status == JobStatus.QUEUED and self.queue.is_queued(job_id):
            return to_public(record)

        self.store.mark_status(job_id, JobStatus.QUEUED)
        await self.queue.enqueue(job_id)
        return self.store.get_public(job_id)

    async def cancel_job(self, job_id: uuid.UUID) -> JobPublic:
        record = self.store.get(job_id)
        if record.status in TERMINAL_STATUSES:
            return to_public(record)

        updated = record.model_copy(
            update={
                "cancelled": True,
                "error_summary": "cancelled",
            }
        )
        # If still pending/queued and not actively running, finalize immediately.
        if record.status in {JobStatus.PENDING, JobStatus.QUEUED}:
            updated = updated.model_copy(
                update={
                    "status": JobStatus.CANCELLED,
                    "completed_at": datetime.now(UTC),
                }
            )
        self.store.update(updated)
        return self.store.get_public(job_id)

    def get_job(self, job_id: uuid.UUID) -> JobPublic:
        return self.store.get_public(job_id)

    def list_jobs(self) -> list[JobPublic]:
        return self.store.list_public()

    def job_events(self, job_id: uuid.UUID) -> list[RequestEventRecord]:
        return self.store.events_for(job_id)

    def job_diagnostics(self, job_id: uuid.UUID) -> list[DiagnosticEventRecord]:
        self.store.get(job_id)  # ensure exists
        return self.diagnostics.store.for_job(job_id)

    def recover_interrupted(self) -> list[uuid.UUID]:
        """Explicit recovery hook for worker restarts."""
        return self.worker.mark_interrupted_jobs()
