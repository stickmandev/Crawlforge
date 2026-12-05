"""Demonstrate proxy registration, simulated health checks, and selection.

Usage (from repo root, with backend venv active):

    PYTHONPATH=backend python examples/proxy_pool.py
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from crawlforge.core.config import Settings
from crawlforge.proxies import (
    HealthCheckRecord,
    ProxyCreate,
    ProxyCredentials,
    ProxyManager,
    SelectionStrategy,
)
from crawlforge.proxies.selection import ProxySelector


def _check(proxy_id: uuid.UUID, success: bool, latency_ms: float = 80.0) -> HealthCheckRecord:
    return HealthCheckRecord(
        id=uuid.uuid4(),
        proxy_id=proxy_id,
        checked_at=datetime.now(UTC),
        success=success,
        latency_ms=latency_ms if success else None,
        failure_category=None if success else "timeout",
    )


def main() -> None:
    settings = Settings(
        APP_ENV="development",
        PROXIES_ENABLED=True,
        PROXY_SELECTION_STRATEGY="highest_score",
    )
    manager = ProxyManager(
        settings=settings,
        selector=ProxySelector(SelectionStrategy.HIGHEST_SCORE),
    )

    fast = manager.add_proxy(
        ProxyCreate(
            name="fast",
            host="10.0.0.10",
            port=8080,
            credentials=ProxyCredentials(username="u", password="secret"),
        )
    )
    flaky = manager.add_proxy(ProxyCreate(name="flaky", host="10.0.0.11", port=8080))

    manager.record_check(fast.id, _check(fast.id, True, latency_ms=40))
    manager.record_check(fast.id, _check(fast.id, True, latency_ms=55))
    for _ in range(3):
        manager.record_check(flaky.id, _check(flaky.id, False))

    print("Proxies (secrets redacted):")
    for proxy in manager.list_proxies():
        print(proxy.model_dump_json(indent=2))
        print("---")

    selected = manager.select_proxy()
    assert selected is not None
    print("Selected:", selected.name)
    print("Redacted URL:", manager.redacted_proxy_url_for(selected))
    print("Score breakdown:", manager.score_breakdown(selected.id).model_dump_json(indent=2))


if __name__ == "__main__":
    main()
