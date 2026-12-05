"""Unit tests for ProxyManager health history, quarantine, and selection."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import httpx
import pytest

from crawlforge.application.proxies import ProxyService
from crawlforge.core.config import Settings
from crawlforge.persistence.models import ProxyStatus
from crawlforge.proxies.health import ProxyHealthChecker
from crawlforge.proxies.manager import ProxyManager
from crawlforge.proxies.models import (
    HealthCheckRecord,
    ProxyCreate,
    ProxyCredentials,
    SelectionStrategy,
)
from crawlforge.proxies.selection import ProxySelector


def _settings(**overrides: object) -> Settings:
    base = {
        "APP_ENV": "test",
        "PROXIES_ENABLED": True,
        "PROXY_SELECTION_STRATEGY": "highest_score",
        "PROXY_HEALTH_PROBE_URL": "https://probe.test/health",
        "PROXY_QUARANTINE_FAILURES": 3,
        "PROXY_QUARANTINE_SCORE": 0.25,
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


def _fake_check(proxy_id: uuid.UUID, success: bool, latency_ms: float = 50.0) -> HealthCheckRecord:
    return HealthCheckRecord(
        id=uuid.uuid4(),
        proxy_id=proxy_id,
        checked_at=datetime.now(UTC),
        success=success,
        latency_ms=latency_ms if success else None,
        failure_category=None if success else "timeout",
        details={"probe_url": "https://probe.test/health"},
    )


@pytest.mark.asyncio
async def test_manager_check_proxy_updates_status() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://probe.test/health"
        return httpx.Response(200, json={"ok": True})

    class Factory:
        def __init__(self, **kwargs):  # type: ignore[no-untyped-def]
            self._kwargs = kwargs

        async def __aenter__(self) -> httpx.AsyncClient:
            return httpx.AsyncClient(transport=httpx.MockTransport(handler))

        async def __aexit__(self, *args: object) -> None:
            return None

    checker = ProxyHealthChecker(
        probe_url="https://probe.test/health",
        client_factory=Factory,
    )
    manager = ProxyManager(settings=_settings(), health_checker=checker)
    public = manager.add_proxy(
        ProxyCreate(
            name="ok-proxy",
            host="proxy.local",
            port=8080,
            credentials=ProxyCredentials(username="u", password="p"),
        )
    )
    check = await manager.check_proxy(public.id)
    assert check.success is True
    updated = manager.get_proxy(public.id)
    assert updated.status == ProxyStatus.HEALTHY
    assert updated.health_score > 0
    assert len(manager.history(public.id)) == 1
    # Public listing still hides secrets
    assert "password" not in updated.model_dump()


def test_unhealthy_proxies_excluded_from_selection() -> None:
    manager = ProxyManager(
        settings=_settings(),
        selector=ProxySelector(SelectionStrategy.HIGHEST_SCORE),
    )
    good = manager.add_proxy(ProxyCreate(name="good", host="1.1.1.1", port=8080))
    bad = manager.add_proxy(ProxyCreate(name="bad", host="2.2.2.2", port=8080))

    for _ in range(3):
        manager.record_check(bad.id, _fake_check(bad.id, success=False))
    manager.record_check(good.id, _fake_check(good.id, success=True, latency_ms=40))

    assert manager.get_proxy(bad.id).status == ProxyStatus.QUARANTINED
    selected = manager.select_proxy()
    assert selected is not None
    assert selected.id == good.id


def test_proxy_pool_can_be_disabled() -> None:
    manager = ProxyManager(settings=_settings())
    manager.add_proxy(ProxyCreate(name="only", host="1.1.1.1", port=8080))
    manager.set_enabled(False)
    assert manager.select_proxy() is None
    assert manager.select_proxy_url() is None


def test_redacted_proxy_url_hides_password() -> None:
    manager = ProxyManager(settings=_settings())
    public = manager.add_proxy(
        ProxyCreate(
            name="auth",
            host="10.0.0.9",
            port=9000,
            credentials=ProxyCredentials(username="alice", password="topsecret"),
        )
    )
    record = manager.registry.get(public.id)
    redacted = manager.redacted_proxy_url_for(record)
    raw = manager.proxy_url_for(record)
    assert "topsecret" in raw
    assert "topsecret" not in redacted
    assert "***" in redacted


def test_selection_is_deterministic_highest_score() -> None:
    manager = ProxyManager(
        settings=_settings(PROXY_SELECTION_STRATEGY="highest_score"),
        selector=ProxySelector(SelectionStrategy.HIGHEST_SCORE),
    )
    a = manager.add_proxy(ProxyCreate(name="a", host="1.1.1.1", port=8080))
    b = manager.add_proxy(ProxyCreate(name="b", host="1.1.1.2", port=8080))
    manager.record_check(a.id, _fake_check(a.id, True, latency_ms=200))
    manager.record_check(b.id, _fake_check(b.id, True, latency_ms=50))
    first = manager.select_proxy()
    second = manager.select_proxy()
    assert first is not None and second is not None
    assert first.id == b.id == second.id


def test_proxy_service_facade() -> None:
    service = ProxyService(ProxyManager(settings=_settings()))
    created = service.add(ProxyCreate(name="svc", host="1.1.1.1", port=8080))
    assert service.get(created.id).name == "svc"
    assert len(service.list()) == 1
    service.disable_pool()
    assert service.select() is None
    service.enable_pool()
    assert service.select() is not None
    service.remove(created.id)
    assert service.list() == []
