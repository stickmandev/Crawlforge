"""Job workers that execute scrape attempts with retries and domain limits."""

from __future__ import annotations

import asyncio
import random
import uuid
from datetime import UTC, datetime

from crawlforge.core.logging import get_logger
from crawlforge.detection.diagnostics import DiagnosticsService
from crawlforge.orchestration.domain_policy import DomainRateLimiter
from crawlforge.orchestration.models import RequestEventRecord, RetryPolicy
from crawlforge.orchestration.queue import JobQueue
from crawlforge.orchestration.retry import compute_backoff_seconds, should_retry
from crawlforge.orchestration.store import JobStore
from crawlforge.persistence.models import JobStatus
from crawlforge.proxies.manager import ProxyManager
from crawlforge.scraping.models import OutcomeCategory, ScrapeRequest, ScrapeResult
from crawlforge.scraping.protocol import ScrapeEngine

logger = get_logger(__name__)


class JobWorker:
    """Pull jobs from the queue and run them through a scrape engine."""

    def __init__(
        self,
        *,
        store: JobStore,
        queue: JobQueue,
        engine: ScrapeEngine,
        domain_limiter: DomainRateLimiter,
        proxy_manager: ProxyManager | None = None,
        diagnostics: DiagnosticsService | None = None,
        concurrency: int = 3,
        rng: random.Random | None = None,
    ) -> None:
        self.store = store
        self.queue = queue
        self.engine = engine
        self.domain_limiter = domain_limiter
        self.proxy_manager = proxy_manager
        self.diagnostics = diagnostics or DiagnosticsService()
        self.concurrency = concurrency
        self._rng = rng or random.Random(0)
        self._tasks: list[asyncio.Task[None]] = []
        self._stopping = asyncio.Event()
        self._active: set[uuid.UUID] = set()

    @property
    def active_count(self) -> int:
        return len(self._active)

    async def start(self) -> None:
        self._stopping.clear()
        for i in range(self.concurrency):
            self._tasks.append(asyncio.create_task(self._loop(i), name=f"crawlforge-worker-{i}"))

    async def stop(self, *, mark_interrupted: bool = True) -> None:
        self._stopping.set()
        for task in self._tasks:
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()
        if mark_interrupted:
            self.mark_interrupted_jobs()

    def mark_interrupted_jobs(self) -> list[uuid.UUID]:
        """Mark RUNNING jobs as failed after an unexpected worker stop/restart."""
        interrupted: list[uuid.UUID] = []
        now = datetime.now(UTC)
        for job in self.store.running_jobs():
            self.store.mark_status(
                job.id,
                JobStatus.FAILED,
                error_summary="interrupted by worker restart",
                completed_at=now,
            )
            interrupted.append(job.id)
        self._active.clear()
        return interrupted

    async def _loop(self, worker_id: int) -> None:
        while not self._stopping.is_set():
            try:
                job_id = await asyncio.wait_for(self.queue.dequeue(), timeout=0.1)
            except TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            try:
                await self._execute_job(job_id)
            finally:
                self.queue.task_done()

    async def _execute_job(self, job_id: uuid.UUID) -> None:
        job = self.store.get(job_id)
        if job.cancelled or job.status == JobStatus.CANCELLED:
            self.store.mark_status(
                job_id,
                JobStatus.CANCELLED,
                completed_at=datetime.now(UTC),
                error_summary=job.error_summary or "cancelled",
            )
            return

        self._active.add(job_id)
        try:
            self.store.mark_status(
                job_id,
                JobStatus.RUNNING,
                started_at=job.started_at or datetime.now(UTC),
                error_summary=None,
            )
            await self._run_with_retries(job_id)
        finally:
            self._active.discard(job_id)

    async def _run_with_retries(self, job_id: uuid.UUID) -> None:
        while True:
            job = self.store.get(job_id)
            if job.cancelled:
                self.store.mark_status(
                    job_id,
                    JobStatus.CANCELLED,
                    completed_at=datetime.now(UTC),
                    error_summary="cancelled",
                )
                return

            policy = RetryPolicy.model_validate(job.configuration.get("retry_policy") or {})
            attempt = job.attempt_count + 1
            self.store.mark_status(job_id, JobStatus.RUNNING, attempt_count=attempt)

            result = await self._scrape_once(job_id)
            self._record_event_and_diagnostics(job_id, result)

            if result.outcome == OutcomeCategory.SUCCESS:
                self.store.mark_status(
                    job_id,
                    JobStatus.SUCCEEDED,
                    completed_at=datetime.now(UTC),
                    result_outcome=result.outcome,
                    result_status_code=result.status_code,
                    result_extracted=result.extracted,
                    error_summary=None,
                )
                return

            job = self.store.get(job_id)
            if job.cancelled:
                self.store.mark_status(
                    job_id,
                    JobStatus.CANCELLED,
                    completed_at=datetime.now(UTC),
                    result_outcome=result.outcome,
                    result_status_code=result.status_code,
                    error_summary="cancelled",
                )
                return

            if should_retry(
                outcome=result.outcome,
                status_code=result.status_code,
                attempt_count=attempt,
                policy=policy,
            ):
                delay = compute_backoff_seconds(attempt, policy, rng=self._rng)
                logger.info(
                    "job.retry_scheduled",
                    job_id=str(job_id),
                    attempt=attempt,
                    delay_seconds=delay,
                    outcome=result.outcome,
                )
                await asyncio.sleep(delay)
                continue

            self.store.mark_status(
                job_id,
                JobStatus.FAILED,
                completed_at=datetime.now(UTC),
                result_outcome=result.outcome,
                result_status_code=result.status_code,
                result_extracted=result.extracted,
                error_summary=result.error_message or result.outcome.value,
            )
            return

    async def _scrape_once(self, job_id: uuid.UUID) -> ScrapeResult:
        job = self.store.get(job_id)
        headers = dict(job.configuration.get("headers") or {})
        timeout = job.configuration.get("timeout_seconds")
        extraction = self.store.extraction_config(job)

        proxy_url = None
        proxy_id = None
        if self.proxy_manager and self.proxy_manager.enabled:
            selected = self.proxy_manager.select_proxy()
            if selected is not None:
                proxy_url = self.proxy_manager.proxy_url_for(selected)
                proxy_id = selected.id

        request = ScrapeRequest(
            url=job.target_url,
            headers=headers,
            timeout_seconds=timeout,
            extraction=extraction,
            proxy_url=proxy_url,
        )

        domain = await self.domain_limiter.acquire(job.target_url)
        try:
            result = await self.engine.scrape(request)
        finally:
            self.domain_limiter.release(domain)

        if proxy_id is not None:
            result = result.model_copy(
                update={"metadata": {**result.metadata, "proxy_id": str(proxy_id)}}
            )
        return result

    def _record_event_and_diagnostics(
        self,
        job_id: uuid.UUID,
        result: ScrapeResult,
    ) -> RequestEventRecord:
        proxy_raw = result.metadata.get("proxy_id")
        proxy_id = uuid.UUID(proxy_raw) if proxy_raw else None
        event = RequestEventRecord(
            id=uuid.uuid4(),
            job_id=job_id,
            proxy_id=proxy_id,
            requested_url=result.requested_url,
            status_code=result.status_code,
            outcome_category=result.outcome.value,
            duration_ms=result.duration_ms,
            metadata={
                "final_url": result.final_url,
                "engine": result.engine,
                "error_message": result.error_message,
                **{k: v for k, v in result.metadata.items() if k != "proxy_id"},
            },
            created_at=datetime.now(UTC),
        )
        self.store.add_event(event)
        self.diagnostics.record_for_result(
            job_id=job_id,
            result=result,
            request_event_id=event.id,
            include_success=False,
        )
        return event
