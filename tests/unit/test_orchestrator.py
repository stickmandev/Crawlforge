"""Unit tests for job orchestration lifecycle, retries, and cancellation."""

from __future__ import annotations

import asyncio
from collections.abc import Callable

import pytest

from crawlforge.application.jobs import JobService
from crawlforge.core.config import Settings
from crawlforge.orchestration.domain_policy import DomainPolicy, DomainRateLimiter
from crawlforge.orchestration.models import JobCreate, RetryPolicy
from crawlforge.orchestration.orchestrator import JobOrchestrator
from crawlforge.orchestration.queue import JobQueue
from crawlforge.orchestration.store import JobStore
from crawlforge.orchestration.worker import JobWorker
from crawlforge.persistence.models import JobStatus
from crawlforge.scraping.models import OutcomeCategory, ScrapeRequest, ScrapeResult


class ScriptedEngine:
    """Scrape engine that returns scripted outcomes in order."""

    name = "http"

    def __init__(self, outcomes: list[Callable[[ScrapeRequest], ScrapeResult]]) -> None:
        self._outcomes = list(outcomes)
        self.calls = 0

    async def scrape(self, request: ScrapeRequest) -> ScrapeResult:
        self.calls += 1
        if not self._outcomes:
            raise AssertionError("No scripted outcomes left")
        producer = self._outcomes.pop(0)
        return producer(request)


def _result(
    request: ScrapeRequest,
    *,
    outcome: OutcomeCategory,
    status_code: int | None = None,
    error: str | None = None,
) -> ScrapeResult:
    return ScrapeResult(
        engine="http",
        requested_url=request.url,
        final_url=request.url,
        status_code=status_code,
        outcome=outcome,
        duration_ms=1.0,
        error_message=error,
        extracted={"ok": True} if outcome == OutcomeCategory.SUCCESS else {},
    )


def _settings(**overrides: object) -> Settings:
    data = {
        "APP_ENV": "test",
        "DEFAULT_MAX_CONCURRENCY": 2,
        "DEFAULT_MAX_RETRIES": 2,
        "RETRY_BASE_DELAY_SECONDS": 0.01,
        "RETRY_MAX_DELAY_SECONDS": 0.05,
        "RETRY_JITTER_RATIO": 0.0,
        "DOMAIN_MAX_CONCURRENCY": 2,
        "DOMAIN_MIN_INTERVAL_SECONDS": 0.0,
        "ALLOW_PRIVATE_NETWORKS": True,
    }
    data.update(overrides)
    return Settings(**data)  # type: ignore[arg-type]


def _orchestrator(engine: ScriptedEngine) -> JobOrchestrator:
    store = JobStore()
    queue = JobQueue()
    limiter = DomainRateLimiter(DomainPolicy(max_concurrency=2, min_interval_seconds=0))
    worker = JobWorker(
        store=store,
        queue=queue,
        engine=engine,
        domain_limiter=limiter,
        concurrency=2,
    )
    return JobOrchestrator(
        settings=_settings(),
        store=store,
        queue=queue,
        engine=engine,
        domain_limiter=limiter,
        worker=worker,
    )


async def _wait_for_terminal(orch: JobOrchestrator, job_id, timeout: float = 2.0):
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        job = orch.get_job(job_id)
        if job.status in {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED}:
            return job
        await asyncio.sleep(0.01)
    return orch.get_job(job_id)


@pytest.mark.asyncio
async def test_job_succeeds_and_records_event() -> None:
    engine = ScriptedEngine(
        [
            lambda req: _result(req, outcome=OutcomeCategory.SUCCESS, status_code=200),
        ]
    )
    orch = _orchestrator(engine)
    await orch.start()
    try:
        created = orch.create_job(JobCreate(name="ok", target_url="https://example.com/page"))
        assert created.status == JobStatus.PENDING
        await orch.start_job(created.id)
        finished = await _wait_for_terminal(orch, created.id)
        assert finished.status == JobStatus.SUCCEEDED
        assert finished.attempt_count == 1
        assert finished.result_outcome == OutcomeCategory.SUCCESS
        events = orch.job_events(created.id)
        assert len(events) == 1
        assert events[0].outcome_category == "success"
        assert events[0].status_code == 200
    finally:
        await orch.stop(mark_interrupted=False)


@pytest.mark.asyncio
async def test_retries_then_succeeds() -> None:
    engine = ScriptedEngine(
        [
            lambda req: _result(req, outcome=OutcomeCategory.TIMEOUT, error="slow"),
            lambda req: _result(req, outcome=OutcomeCategory.SUCCESS, status_code=200),
        ]
    )
    orch = _orchestrator(engine)
    await orch.start()
    try:
        created = orch.create_job(
            JobCreate(
                name="retry-ok",
                target_url="https://example.com/retry",
                retry_policy=RetryPolicy(max_retries=2, base_delay_seconds=0.01, jitter_ratio=0),
            )
        )
        await orch.start_job(created.id)
        finished = await _wait_for_terminal(orch, created.id)
        assert finished.status == JobStatus.SUCCEEDED
        assert finished.attempt_count == 2
        assert engine.calls == 2
        assert len(orch.job_events(created.id)) == 2
    finally:
        await orch.stop(mark_interrupted=False)


@pytest.mark.asyncio
async def test_does_not_retry_forbidden() -> None:
    engine = ScriptedEngine(
        [
            lambda req: _result(
                req,
                outcome=OutcomeCategory.HTTP_CLIENT_ERROR,
                status_code=403,
                error="denied",
            ),
        ]
    )
    orch = _orchestrator(engine)
    await orch.start()
    try:
        created = orch.create_job(
            JobCreate(
                name="denied",
                target_url="https://example.com/secret",
                retry_policy=RetryPolicy(max_retries=5, base_delay_seconds=0.01, jitter_ratio=0),
            )
        )
        await orch.start_job(created.id)
        finished = await _wait_for_terminal(orch, created.id)
        assert finished.status == JobStatus.FAILED
        assert finished.attempt_count == 1
        assert engine.calls == 1
        assert finished.result_status_code == 403
        diagnostics = orch.job_diagnostics(created.id)
        assert diagnostics
        assert diagnostics[0].category.value == "access_denied"
    finally:
        await orch.stop(mark_interrupted=False)


@pytest.mark.asyncio
async def test_cancel_pending_job() -> None:
    engine = ScriptedEngine([])
    orch = _orchestrator(engine)
    created = orch.create_job(JobCreate(name="cancel-me", target_url="https://example.com"))
    cancelled = await orch.cancel_job(created.id)
    assert cancelled.status == JobStatus.CANCELLED


@pytest.mark.asyncio
async def test_cancel_running_job() -> None:
    started = asyncio.Event()

    async def slow_success(request: ScrapeRequest) -> ScrapeResult:
        started.set()
        await asyncio.sleep(0.2)
        return _result(request, outcome=OutcomeCategory.SUCCESS, status_code=200)

    class SlowEngine:
        name = "http"

        async def scrape(self, request: ScrapeRequest) -> ScrapeResult:
            return await slow_success(request)

    store = JobStore()
    queue = JobQueue()
    limiter = DomainRateLimiter(DomainPolicy(max_concurrency=1, min_interval_seconds=0))
    engine = SlowEngine()
    worker = JobWorker(
        store=store,
        queue=queue,
        engine=engine,
        domain_limiter=limiter,
        concurrency=1,
    )
    orch = JobOrchestrator(
        settings=_settings(),
        store=store,
        queue=queue,
        engine=engine,
        domain_limiter=limiter,
        worker=worker,
    )
    await orch.start()
    try:
        created = orch.create_job(JobCreate(name="slow", target_url="https://example.com/slow"))
        await orch.start_job(created.id)
        await asyncio.wait_for(started.wait(), timeout=1)
        await orch.cancel_job(created.id)
        finished = await _wait_for_terminal(orch, created.id, timeout=2)
        # May finish succeeded if scrape completed before cancel observed, or cancelled.
        assert finished.status in {JobStatus.CANCELLED, JobStatus.SUCCEEDED}
    finally:
        await orch.stop(mark_interrupted=False)


@pytest.mark.asyncio
async def test_idempotency_key_reuses_active_job() -> None:
    engine = ScriptedEngine(
        [lambda req: _result(req, outcome=OutcomeCategory.SUCCESS, status_code=200)]
    )
    orch = _orchestrator(engine)
    first = orch.create_job(
        JobCreate(name="a", target_url="https://example.com", idempotency_key="abc")
    )
    second = orch.create_job(
        JobCreate(name="b", target_url="https://example.com", idempotency_key="abc")
    )
    assert first.id == second.id


@pytest.mark.asyncio
async def test_recover_interrupted_running_jobs() -> None:
    engine = ScriptedEngine([])
    orch = _orchestrator(engine)
    created = orch.create_job(JobCreate(name="run", target_url="https://example.com"))
    orch.store.mark_status(created.id, JobStatus.RUNNING)
    interrupted = orch.recover_interrupted()
    assert created.id in interrupted
    assert orch.get_job(created.id).status == JobStatus.FAILED
    assert "interrupted" in (orch.get_job(created.id).error_summary or "")


@pytest.mark.asyncio
async def test_duplicate_start_does_not_double_enqueue() -> None:
    gate = asyncio.Event()

    class BlockingEngine:
        name = "http"

        async def scrape(self, request: ScrapeRequest) -> ScrapeResult:
            await gate.wait()
            return _result(request, outcome=OutcomeCategory.SUCCESS, status_code=200)

    store = JobStore()
    queue = JobQueue()
    limiter = DomainRateLimiter(DomainPolicy(max_concurrency=1, min_interval_seconds=0))
    engine = BlockingEngine()
    worker = JobWorker(
        store=store,
        queue=queue,
        engine=engine,
        domain_limiter=limiter,
        concurrency=1,
    )
    orch = JobOrchestrator(
        settings=_settings(),
        store=store,
        queue=queue,
        engine=engine,
        domain_limiter=limiter,
        worker=worker,
    )
    await orch.start()
    try:
        created = orch.create_job(JobCreate(name="once", target_url="https://example.com"))
        await orch.start_job(created.id)
        # Second start while queued/running should not raise duplicate enqueue once dequeued.
        await asyncio.sleep(0.05)
        again = await orch.start_job(created.id)
        assert again.id == created.id
        gate.set()
        finished = await _wait_for_terminal(orch, created.id)
        assert finished.status == JobStatus.SUCCEEDED
    finally:
        await orch.stop(mark_interrupted=False)


@pytest.mark.asyncio
async def test_job_service_facade() -> None:
    engine = ScriptedEngine(
        [lambda req: _result(req, outcome=OutcomeCategory.SUCCESS, status_code=200)]
    )
    orch = _orchestrator(engine)
    service = JobService(orch)
    await orch.start()
    try:
        created = service.create(JobCreate(name="svc", target_url="https://example.com"))
        await service.start(created.id)
        finished = await _wait_for_terminal(orch, created.id)
        assert finished.status == JobStatus.SUCCEEDED
        assert service.get(created.id).name == "svc"
        assert len(service.list()) == 1
        assert len(service.events(created.id)) == 1
    finally:
        await orch.stop(mark_interrupted=False)
