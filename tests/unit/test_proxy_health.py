"""Unit tests for ProxyHealthChecker with mocked HTTP transport."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import httpx
import pytest

from crawlforge.proxies.health import ProxyHealthChecker
from crawlforge.proxies.models import ProxyRecord


def _record() -> ProxyRecord:
    now = datetime.now(UTC)
    return ProxyRecord(
        id=uuid.uuid4(),
        name="probe-target",
        scheme="http",
        host="proxy.test",
        port=8080,
        created_at=now,
        updated_at=now,
    )


class _ClientFactory:
    def __init__(self, transport: httpx.BaseTransport, **kwargs):  # type: ignore[no-untyped-def]
        self._transport = transport
        self.kwargs = kwargs

    async def __aenter__(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=self._transport)

    async def __aexit__(self, *args: object) -> None:
        return None


@pytest.mark.asyncio
async def test_health_check_success() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="ok")

    transport = httpx.MockTransport(handler)
    checker = ProxyHealthChecker(
        probe_url="https://probe.test/",
        client_factory=lambda **kw: _ClientFactory(transport, **kw),
    )
    result = await checker.check(_record())
    assert result.success is True
    assert result.latency_ms is not None
    assert result.failure_category is None
    assert result.details["status_code"] == 200


@pytest.mark.asyncio
async def test_health_check_http_failure() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(502, text="bad gateway")

    transport = httpx.MockTransport(handler)
    checker = ProxyHealthChecker(
        probe_url="https://probe.test/",
        client_factory=lambda **kw: _ClientFactory(transport, **kw),
    )
    result = await checker.check(_record())
    assert result.success is False
    assert result.failure_category == "http_error"


@pytest.mark.asyncio
async def test_health_check_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    transport = httpx.MockTransport(handler)
    checker = ProxyHealthChecker(
        probe_url="https://probe.test/",
        client_factory=lambda **kw: _ClientFactory(transport, **kw),
    )
    result = await checker.check(_record())
    assert result.success is False
    assert result.failure_category == "timeout"


def test_rejects_non_http_probe() -> None:
    with pytest.raises(ValueError):
        ProxyHealthChecker(probe_url="ftp://probe.test/")
