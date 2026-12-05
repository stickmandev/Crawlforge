"""Run a scripted job through the orchestrator (no external network).

Usage:

    PYTHONPATH=backend python examples/job_orchestration.py
"""

from __future__ import annotations

import asyncio

from crawlforge.core.config import Settings
from crawlforge.orchestration import JobCreate, JobOrchestrator, RetryPolicy
from crawlforge.orchestration.domain_policy import DomainPolicy, DomainRateLimiter
from crawlforge.orchestration.queue import JobQueue
from crawlforge.orchestration.store import JobStore
from crawlforge.orchestration.worker import JobWorker
from crawlforge.scraping.models import OutcomeCategory, ScrapeRequest, ScrapeResult


class DemoEngine:
    name = "http"

    def __init__(self) -> None:
        self.calls = 0

    async def scrape(self, request: ScrapeRequest) -> ScrapeResult:
        self.calls += 1
        if self.calls == 1:
            return ScrapeResult(
                engine="http",
                requested_url=request.url,
                outcome=OutcomeCategory.TIMEOUT,
                duration_ms=5,
                error_message="simulated timeout",
            )
        return ScrapeResult(
            engine="http",
            requested_url=request.url,
            final_url=request.url,
            status_code=200,
            outcome=OutcomeCategory.SUCCESS,
            duration_ms=8,
            extracted={"title": "demo"},
        )


async def main() -> None:
    settings = Settings(
        APP_ENV="development",
        DEFAULT_MAX_CONCURRENCY=1,
        RETRY_BASE_DELAY_SECONDS=0.05,
        RETRY_JITTER_RATIO=0,
    )
    engine = DemoEngine()
    store = JobStore()
    queue = JobQueue()
    limiter = DomainRateLimiter(DomainPolicy(max_concurrency=1, min_interval_seconds=0))
    worker = JobWorker(
        store=store,
        queue=queue,
        engine=engine,
        domain_limiter=limiter,
        concurrency=1,
    )
    orch = JobOrchestrator(
        settings=settings,
        store=store,
        queue=queue,
        engine=engine,
        domain_limiter=limiter,
        worker=worker,
    )

    await orch.start()
    try:
        job = orch.create_job(
            JobCreate(
                name="demo-job",
                target_url="https://example.com/demo",
                retry_policy=RetryPolicy(max_retries=2, base_delay_seconds=0.05, jitter_ratio=0),
            )
        )
        await orch.start_job(job.id)

        for _ in range(100):
            current = orch.get_job(job.id)
            if current.status.value in {"succeeded", "failed", "cancelled"}:
                break
            await asyncio.sleep(0.02)

        final = orch.get_job(job.id)
        print(final.model_dump_json(indent=2))
        print("events:")
        for event in orch.job_events(job.id):
            print(event.model_dump_json(indent=2))
    finally:
        await orch.stop(mark_interrupted=False)


if __name__ == "__main__":
    asyncio.run(main())
