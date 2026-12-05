"""Proxy health checking against an approved probe endpoint."""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime
from typing import Any

import httpx

from crawlforge.proxies.credentials import build_proxy_url
from crawlforge.proxies.models import HealthCheckRecord, ProxyCredentials, ProxyRecord


class ProxyHealthChecker:
    """Run a single health probe through a candidate proxy."""

    def __init__(
        self,
        *,
        probe_url: str,
        timeout_seconds: float = 5.0,
        client_factory: Any | None = None,
    ) -> None:
        if not probe_url.startswith(("http://", "https://")):
            msg = "probe_url must be an http(s) URL"
            raise ValueError(msg)
        self.probe_url = probe_url
        self.timeout_seconds = timeout_seconds
        self._client_factory = client_factory or httpx.AsyncClient

    async def check(
        self,
        record: ProxyRecord,
        credentials: ProxyCredentials | None = None,
    ) -> HealthCheckRecord:
        proxy_url = build_proxy_url(record, credentials)
        started = time.perf_counter()
        details: dict[str, Any] = {"probe_url": self.probe_url}

        try:
            async with self._client_factory(
                proxy=proxy_url,
                timeout=self.timeout_seconds,
                follow_redirects=True,
            ) as client:
                response = await client.get(self.probe_url)
            latency_ms = round((time.perf_counter() - started) * 1000, 3)
            details["status_code"] = response.status_code
            success = 200 <= response.status_code < 400
            failure_category = None if success else "http_error"
            return HealthCheckRecord(
                id=uuid.uuid4(),
                proxy_id=record.id,
                checked_at=datetime.now(UTC),
                success=success,
                latency_ms=latency_ms,
                failure_category=failure_category,
                details=details,
            )
        except httpx.TimeoutException as exc:
            return HealthCheckRecord(
                id=uuid.uuid4(),
                proxy_id=record.id,
                checked_at=datetime.now(UTC),
                success=False,
                latency_ms=round((time.perf_counter() - started) * 1000, 3),
                failure_category="timeout",
                details={**details, "error": str(exc), "exception_type": type(exc).__name__},
            )
        except httpx.HTTPError as exc:
            return HealthCheckRecord(
                id=uuid.uuid4(),
                proxy_id=record.id,
                checked_at=datetime.now(UTC),
                success=False,
                latency_ms=round((time.perf_counter() - started) * 1000, 3),
                failure_category="network_error",
                details={**details, "error": str(exc), "exception_type": type(exc).__name__},
            )
