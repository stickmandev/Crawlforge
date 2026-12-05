"""API integration tests for versioned endpoints."""

from __future__ import annotations

from collections.abc import AsyncGenerator

import httpx
import pytest
import pytest_asyncio
from httpx import ASGITransport

from crawlforge.api.state import AppState, reset_state, set_state
from crawlforge.core.config import Settings, clear_settings_cache
from crawlforge.main import create_app
from crawlforge.orchestration.domain_policy import DomainPolicy, DomainRateLimiter
from crawlforge.orchestration.queue import JobQueue
from crawlforge.orchestration.store import JobStore
from crawlforge.orchestration.worker import JobWorker
from crawlforge.scraping.models import OutcomeCategory, ScrapeRequest, ScrapeResult


class OkEngine:
    name = "http"

    async def scrape(self, request: ScrapeRequest) -> ScrapeResult:
        return ScrapeResult(
            engine="http",
            requested_url=request.url,
            final_url=request.url,
            status_code=200,
            outcome=OutcomeCategory.SUCCESS,
            duration_ms=5,
            extracted={"ok": True},
        )


@pytest_asyncio.fixture
async def api_client() -> AsyncGenerator[httpx.AsyncClient, None]:
    clear_settings_cache()
    reset_state()
    settings = Settings(
        APP_ENV="test",
        ALLOW_PRIVATE_NETWORKS=True,
        DEFAULT_MAX_CONCURRENCY=1,
        RETRY_BASE_DELAY_SECONDS=0.01,
        RETRY_JITTER_RATIO=0,
        CORS_ORIGINS="http://localhost:3737",
        API_KEY=None,
    )
    state = AppState.build(settings)
    # Replace engine with scripted one for deterministic job execution.
    store = JobStore()
    queue = JobQueue()
    limiter = DomainRateLimiter(DomainPolicy(max_concurrency=2, min_interval_seconds=0))
    engine = OkEngine()
    worker = JobWorker(
        store=store,
        queue=queue,
        engine=engine,
        domain_limiter=limiter,
        proxy_manager=state.proxies,
        diagnostics=state.diagnostics,
        concurrency=1,
    )
    from crawlforge.orchestration.orchestrator import JobOrchestrator

    state.orchestrator = JobOrchestrator(
        settings=settings,
        store=store,
        queue=queue,
        engine=engine,
        domain_limiter=limiter,
        proxy_manager=state.proxies,
        diagnostics=state.diagnostics,
        worker=worker,
    )
    set_state(state)
    await state.orchestrator.start()
    state.started = True

    app = create_app()
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    await state.orchestrator.stop(mark_interrupted=False)
    state.started = False
    reset_state()
    clear_settings_cache()


@pytest.mark.asyncio
async def test_health_and_ready(api_client: httpx.AsyncClient) -> None:
    health = await api_client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    ready = await api_client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["workers_started"] is True


@pytest.mark.asyncio
async def test_job_lifecycle_and_events(api_client: httpx.AsyncClient) -> None:
    created = await api_client.post(
        "/api/v1/jobs",
        json={
            "name": "api-job",
            "target_url": "https://example.com/item",
            "start": True,
            "extraction": {"css_selectors": {"ok": "body"}},
        },
    )
    assert created.status_code == 201
    job_id = created.json()["id"]

    # Poll briefly for completion
    import asyncio

    final = None
    for _ in range(50):
        resp = await api_client.get(f"/api/v1/jobs/{job_id}")
        final = resp.json()
        if final["status"] in {"succeeded", "failed", "cancelled"}:
            break
        await asyncio.sleep(0.02)

    assert final is not None
    assert final["status"] == "succeeded"

    events = await api_client.get(f"/api/v1/jobs/{job_id}/events")
    assert events.status_code == 200
    assert events.json()["total"] >= 1

    listed = await api_client.get("/api/v1/jobs", params={"status": "succeeded"})
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1


@pytest.mark.asyncio
async def test_proxy_crud_without_leaking_secrets(api_client: httpx.AsyncClient) -> None:
    created = await api_client.post(
        "/api/v1/proxies",
        json={
            "name": "edge",
            "host": "10.0.0.3",
            "port": 8080,
            "username": "alice",
            "password": "super-secret",
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["has_credentials"] is True
    assert "password" not in body
    assert "super-secret" not in created.text

    listed = await api_client.get("/api/v1/proxies")
    assert listed.json()["total"] == 1

    proxy_id = body["id"]
    score = await api_client.get(f"/api/v1/proxies/{proxy_id}/score")
    assert score.status_code == 200
    assert "formula" in score.json()

    deleted = await api_client.delete(f"/api/v1/proxies/{proxy_id}")
    assert deleted.status_code == 204


@pytest.mark.asyncio
async def test_analytics_overview(api_client: httpx.AsyncClient) -> None:
    resp = await api_client.get("/api/v1/analytics/overview", params={"window_hours": 24})
    assert resp.status_code == 200
    payload = resp.json()
    assert "jobs" in payload
    assert "facts_vs_estimates" in payload
    assert payload["jobs"]["meta"]["window_start"]


@pytest.mark.asyncio
async def test_cancel_job(api_client: httpx.AsyncClient) -> None:
    created = await api_client.post(
        "/api/v1/jobs",
        json={"name": "cancel-api", "target_url": "https://example.com", "start": False},
    )
    job_id = created.json()["id"]
    cancelled = await api_client.post(f"/api/v1/jobs/{job_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"


@pytest.mark.asyncio
async def test_api_key_required_when_configured() -> None:
    clear_settings_cache()
    reset_state()
    settings = Settings(APP_ENV="test", API_KEY="secret-key")
    state = AppState.build(settings)
    set_state(state)
    app = create_app()
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        denied = await client.get("/api/v1/jobs")
        assert denied.status_code == 401
        allowed = await client.get("/api/v1/jobs", headers={"X-API-Key": "secret-key"})
        assert allowed.status_code == 200
        # Health remains open
        health = await client.get("/health")
        assert health.status_code == 200
    reset_state()
    clear_settings_cache()
