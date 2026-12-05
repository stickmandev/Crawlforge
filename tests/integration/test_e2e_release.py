"""End-to-end release smoke: API job + analytics + SSRF rejection."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator

import httpx
import pytest
import pytest_asyncio
from httpx import ASGITransport

from crawlforge.api.state import AppState, reset_state, set_state
from crawlforge.core.config import Settings, clear_settings_cache
from crawlforge.main import create_app
from crawlforge.orchestration.domain_policy import DomainPolicy, DomainRateLimiter
from crawlforge.orchestration.orchestrator import JobOrchestrator
from crawlforge.orchestration.queue import JobQueue
from crawlforge.orchestration.store import JobStore
from crawlforge.orchestration.worker import JobWorker
from crawlforge.scraping.models import OutcomeCategory, ScrapeRequest, ScrapeResult


class OkEngine:
    name = "http"

    async def scrape(self, request: ScrapeRequest) -> ScrapeResult:
        if "127.0.0.1" in request.url or request.url.startswith("file:"):
            return ScrapeResult(
                engine="http",
                requested_url=request.url,
                outcome=OutcomeCategory.BLOCKED_URL,
                duration_ms=1,
                error_message="blocked",
            )
        return ScrapeResult(
            engine="http",
            requested_url=request.url,
            final_url=request.url,
            status_code=200,
            outcome=OutcomeCategory.SUCCESS,
            duration_ms=4,
            body_text="<html>ok</html>",
        )


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[httpx.AsyncClient, None]:
    clear_settings_cache()
    reset_state()
    settings = Settings(
        APP_ENV="test",
        ALLOW_PRIVATE_NETWORKS=False,
        DEFAULT_MAX_CONCURRENCY=1,
        RETRY_JITTER_RATIO=0,
        RETRY_BASE_DELAY_SECONDS=0.01,
    )
    state = AppState.build(settings)
    store = JobStore()
    queue = JobQueue()
    limiter = DomainRateLimiter(DomainPolicy(max_concurrency=1, min_interval_seconds=0))
    engine = OkEngine()
    worker = JobWorker(
        store=store,
        queue=queue,
        engine=engine,
        domain_limiter=limiter,
        diagnostics=state.diagnostics,
        concurrency=1,
    )
    state.orchestrator = JobOrchestrator(
        settings=settings,
        store=store,
        queue=queue,
        engine=engine,
        domain_limiter=limiter,
        diagnostics=state.diagnostics,
        worker=worker,
    )
    set_state(state)
    await state.orchestrator.start()
    state.started = True
    app = create_app()
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    await state.orchestrator.stop(mark_interrupted=False)
    reset_state()
    clear_settings_cache()


@pytest.mark.asyncio
async def test_e2e_job_analytics_and_ssrf_rejection(client: httpx.AsyncClient) -> None:
    health = await client.get("/health")
    assert health.status_code == 200

    created = await client.post(
        "/api/v1/jobs",
        json={
            "name": "release-smoke",
            "target_url": "https://example.com/release",
            "start": True,
        },
    )
    assert created.status_code == 201
    job_id = created.json()["id"]

    final = None
    for _ in range(50):
        resp = await client.get(f"/api/v1/jobs/{job_id}")
        final = resp.json()
        if final["status"] in {"succeeded", "failed", "cancelled"}:
            break
        await asyncio.sleep(0.02)
    assert final is not None
    assert final["status"] == "succeeded"

    overview = await client.get("/api/v1/analytics/overview")
    assert overview.status_code == 200
    body = overview.json()
    assert body["jobs"]["total_jobs"] >= 1
    assert "measured_facts" in body["facts_vs_estimates"]

    # SSRF-ish private target should still be creatable but fail safely when executed.
    blocked = await client.post(
        "/api/v1/jobs",
        json={
            "name": "ssrf-probe",
            "target_url": "http://127.0.0.1/admin",
            "start": True,
            "retry_policy": {
                "max_retries": 0,
                "base_delay_seconds": 0.01,
                "max_delay_seconds": 0.05,
                "jitter_ratio": 0,
            },
        },
    )
    assert blocked.status_code == 201
    blocked_id = blocked.json()["id"]
    blocked_final = None
    for _ in range(50):
        resp = await client.get(f"/api/v1/jobs/{blocked_id}")
        blocked_final = resp.json()
        if blocked_final["status"] in {"succeeded", "failed", "cancelled"}:
            break
        await asyncio.sleep(0.02)
    assert blocked_final is not None
    assert blocked_final["status"] == "failed"
    assert blocked_final["result_outcome"] == "blocked_url"
