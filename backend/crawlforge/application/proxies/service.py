"""Application-layer proxy use cases."""

from __future__ import annotations

import uuid

from crawlforge.proxies.manager import ProxyManager
from crawlforge.proxies.models import (
    HealthCheckRecord,
    HealthScoreBreakdown,
    ProxyCreate,
    ProxyPublic,
)


class ProxyService:
    """Thin use-case wrapper around ProxyManager."""

    def __init__(self, manager: ProxyManager | None = None) -> None:
        self._manager = manager or ProxyManager()

    @property
    def manager(self) -> ProxyManager:
        return self._manager

    def add(self, payload: ProxyCreate) -> ProxyPublic:
        return self._manager.add_proxy(payload)

    def remove(self, proxy_id: uuid.UUID) -> None:
        self._manager.remove_proxy(proxy_id)

    def list(self) -> list[ProxyPublic]:
        return self._manager.list_proxies()

    def get(self, proxy_id: uuid.UUID) -> ProxyPublic:
        return self._manager.get_proxy(proxy_id)

    def disable_pool(self) -> None:
        self._manager.set_enabled(False)

    def enable_pool(self) -> None:
        self._manager.set_enabled(True)

    async def health_check(self, proxy_id: uuid.UUID) -> HealthCheckRecord:
        return await self._manager.check_proxy(proxy_id)

    def history(self, proxy_id: uuid.UUID) -> list[HealthCheckRecord]:
        return self._manager.history(proxy_id)

    def score(self, proxy_id: uuid.UUID) -> HealthScoreBreakdown:
        return self._manager.score_breakdown(proxy_id)

    def select(self) -> ProxyPublic | None:
        record = self._manager.select_proxy()
        if record is None:
            return None
        return self._manager.get_proxy(record.id)
