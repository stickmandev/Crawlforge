"""Deterministic proxy selection strategies."""

from __future__ import annotations

from collections.abc import Sequence

from crawlforge.persistence.models import ProxyStatus
from crawlforge.proxies.models import ProxyRecord, SelectionStrategy

# Statuses eligible for normal selection.
ELIGIBLE_STATUSES = frozenset(
    {
        ProxyStatus.UNKNOWN,
        ProxyStatus.HEALTHY,
        ProxyStatus.DEGRADED,
    }
)


class ProxySelector:
    """Select an eligible proxy using a documented, deterministic strategy."""

    def __init__(self, strategy: SelectionStrategy = SelectionStrategy.HIGHEST_SCORE) -> None:
        self.strategy = strategy
        self._rr_index = 0

    def reset(self) -> None:
        self._rr_index = 0

    def eligible(self, proxies: Sequence[ProxyRecord]) -> list[ProxyRecord]:
        return [p for p in proxies if p.enabled and p.status in ELIGIBLE_STATUSES]

    def select(self, proxies: Sequence[ProxyRecord]) -> ProxyRecord | None:
        candidates = self.eligible(proxies)
        if not candidates:
            return None

        if self.strategy == SelectionStrategy.FIRST_AVAILABLE:
            return sorted(candidates, key=lambda p: (p.name, str(p.id)))[0]

        if self.strategy == SelectionStrategy.HIGHEST_SCORE:
            return sorted(
                candidates,
                key=lambda p: (-p.health_score, p.name, str(p.id)),
            )[0]

        if self.strategy == SelectionStrategy.ROUND_ROBIN:
            ordered = sorted(candidates, key=lambda p: (p.name, str(p.id)))
            chosen = ordered[self._rr_index % len(ordered)]
            self._rr_index += 1
            return chosen

        msg = f"Unsupported strategy: {self.strategy}"
        raise ValueError(msg)
