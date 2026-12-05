"""Unit tests for deterministic proxy selection."""

import uuid
from datetime import UTC, datetime

from crawlforge.persistence.models import ProxyStatus
from crawlforge.proxies.models import ProxyRecord, SelectionStrategy
from crawlforge.proxies.selection import ProxySelector


def _proxy(
    name: str,
    *,
    score: float = 0.0,
    status: ProxyStatus = ProxyStatus.HEALTHY,
    enabled: bool = True,
) -> ProxyRecord:
    now = datetime.now(UTC)
    return ProxyRecord(
        id=uuid.uuid4(),
        name=name,
        scheme="http",
        host="127.0.0.1",
        port=8080,
        enabled=enabled,
        status=status,
        health_score=score,
        created_at=now,
        updated_at=now,
    )


def test_excludes_disabled_and_quarantined() -> None:
    proxies = [
        _proxy("a", score=1.0, status=ProxyStatus.QUARANTINED),
        _proxy("b", score=0.9, enabled=False),
        _proxy("c", score=0.5, status=ProxyStatus.HEALTHY),
    ]
    selector = ProxySelector(SelectionStrategy.HIGHEST_SCORE)
    chosen = selector.select(proxies)
    assert chosen is not None
    assert chosen.name == "c"


def test_highest_score_is_deterministic() -> None:
    proxies = [
        _proxy("beta", score=0.7),
        _proxy("alpha", score=0.9),
        _proxy("gamma", score=0.9),
    ]
    selector = ProxySelector(SelectionStrategy.HIGHEST_SCORE)
    # Tie on score → alphabetical name
    first = selector.select(proxies)
    second = selector.select(proxies)
    assert first is not None and second is not None
    assert first.name == "alpha"
    assert second.name == "alpha"


def test_round_robin_cycles_deterministically() -> None:
    proxies = [_proxy("a", score=0.5), _proxy("b", score=0.5), _proxy("c", score=0.5)]
    selector = ProxySelector(SelectionStrategy.ROUND_ROBIN)
    names = [selector.select(proxies).name for _ in range(6)]  # type: ignore[union-attr]
    assert names == ["a", "b", "c", "a", "b", "c"]


def test_first_available_sorted_by_name() -> None:
    proxies = [_proxy("zeta"), _proxy("alpha"), _proxy("mike")]
    selector = ProxySelector(SelectionStrategy.FIRST_AVAILABLE)
    chosen = selector.select(proxies)
    assert chosen is not None
    assert chosen.name == "alpha"


def test_no_eligible_returns_none() -> None:
    proxies = [_proxy("x", status=ProxyStatus.QUARANTINED)]
    assert ProxySelector().select(proxies) is None
