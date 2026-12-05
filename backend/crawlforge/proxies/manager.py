"""Proxy manager: registry + health + scoring + selection."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import UTC, datetime

from crawlforge.core.config import Settings, get_settings
from crawlforge.core.exceptions import ValidationError
from crawlforge.proxies.credentials import build_proxy_url, redact_proxy_url
from crawlforge.proxies.health import ProxyHealthChecker
from crawlforge.proxies.models import (
    HealthCheckRecord,
    HealthScoreBreakdown,
    ProxyCreate,
    ProxyPublic,
    ProxyRecord,
    SelectionStrategy,
    to_public,
)
from crawlforge.proxies.registry import ProxyRegistry
from crawlforge.proxies.scoring import compute_health_score
from crawlforge.proxies.selection import ProxySelector


class ProxyManager:
    """High-level facade for proxy pool operations."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        registry: ProxyRegistry | None = None,
        selector: ProxySelector | None = None,
        health_checker: ProxyHealthChecker | None = None,
        history_limit: int = 20,
        proxies_enabled: bool | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self.registry = registry or ProxyRegistry()
        self.selector = selector or ProxySelector(
            SelectionStrategy(self._settings.proxy_selection_strategy)
        )
        self._history_limit = history_limit
        self._history: dict[uuid.UUID, list[HealthCheckRecord]] = defaultdict(list)
        self._proxies_enabled = (
            self._settings.proxies_enabled if proxies_enabled is None else proxies_enabled
        )
        self._health_checker = health_checker or ProxyHealthChecker(
            probe_url=self._settings.proxy_health_probe_url,
            timeout_seconds=self._settings.proxy_health_timeout_seconds,
        )

    @property
    def enabled(self) -> bool:
        return self._proxies_enabled

    def set_enabled(self, enabled: bool) -> None:
        self._proxies_enabled = enabled

    def add_proxy(self, payload: ProxyCreate) -> ProxyPublic:
        return self.registry.add(payload)

    def remove_proxy(self, proxy_id: uuid.UUID) -> None:
        self.registry.remove(proxy_id)
        self._history.pop(proxy_id, None)

    def list_proxies(self) -> list[ProxyPublic]:
        return self.registry.list_public()

    def get_proxy(self, proxy_id: uuid.UUID) -> ProxyPublic:
        return self.registry.get_public(proxy_id)

    def history(self, proxy_id: uuid.UUID) -> list[HealthCheckRecord]:
        self.registry.get(proxy_id)  # ensure exists
        return list(self._history.get(proxy_id, []))

    def score_breakdown(self, proxy_id: uuid.UUID) -> HealthScoreBreakdown:
        record = self.registry.get(proxy_id)
        return compute_health_score(
            self._history.get(proxy_id, []),
            consecutive_failures=record.consecutive_failures,
            success_weight=self._settings.proxy_score_success_weight,
            latency_weight=self._settings.proxy_score_latency_weight,
            latency_budget_ms=self._settings.proxy_latency_budget_ms,
            healthy_threshold=self._settings.proxy_healthy_threshold,
            degraded_threshold=self._settings.proxy_degraded_threshold,
            quarantine_failures=self._settings.proxy_quarantine_failures,
            quarantine_score=self._settings.proxy_quarantine_score,
        )

    async def check_proxy(self, proxy_id: uuid.UUID) -> HealthCheckRecord:
        record = self.registry.get(proxy_id)
        credentials = self.registry.credentials_for(record)
        result = await self._health_checker.check(record, credentials)
        self.record_check(proxy_id, result)
        return result

    def record_check(self, proxy_id: uuid.UUID, check: HealthCheckRecord) -> ProxyPublic:
        """Apply a health-check result (useful for simulated/unit tests)."""
        record = self.registry.get(proxy_id)
        history = self._history[proxy_id]
        history.append(check)
        if len(history) > self._history_limit:
            del history[: len(history) - self._history_limit]

        consecutive = 0 if check.success else record.consecutive_failures + 1
        breakdown = compute_health_score(
            history,
            consecutive_failures=consecutive,
            success_weight=self._settings.proxy_score_success_weight,
            latency_weight=self._settings.proxy_score_latency_weight,
            latency_budget_ms=self._settings.proxy_latency_budget_ms,
            healthy_threshold=self._settings.proxy_healthy_threshold,
            degraded_threshold=self._settings.proxy_degraded_threshold,
            quarantine_failures=self._settings.proxy_quarantine_failures,
            quarantine_score=self._settings.proxy_quarantine_score,
        )
        updated = record.model_copy(
            update={
                "health_score": breakdown.score,
                "status": breakdown.status,
                "consecutive_failures": consecutive,
                "updated_at": datetime.now(UTC),
            }
        )
        self.registry.update_record(updated)
        return to_public(updated)

    def select_proxy(self) -> ProxyRecord | None:
        if not self._proxies_enabled:
            return None
        return self.selector.select(self.registry.list_records())

    def proxy_url_for(self, record: ProxyRecord) -> str:
        credentials = self.registry.credentials_for(record)
        return build_proxy_url(record, credentials)

    def redacted_proxy_url_for(self, record: ProxyRecord) -> str:
        return redact_proxy_url(self.proxy_url_for(record))

    def select_proxy_url(self) -> str | None:
        """Select an eligible proxy and return its (secret-bearing) URL.

        Callers must not log the raw return value; use ``redacted_proxy_url_for``.
        """
        selected = self.select_proxy()
        if selected is None:
            return None
        return self.proxy_url_for(selected)

    def require_probe_url(self, url: str) -> None:
        allowed = self._settings.proxy_health_probe_url
        if url.rstrip("/") != allowed.rstrip("/"):
            raise ValidationError(
                "Health checks must use the configured approved probe URL",
                code="PROBE_URL_NOT_ALLOWED",
            )
