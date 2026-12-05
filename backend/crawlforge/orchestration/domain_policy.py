"""Per-domain concurrency and rate limiting."""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict
from urllib.parse import urlparse

from crawlforge.orchestration.models import DomainPolicy


def domain_from_url(url: str) -> str:
    host = urlparse(url).hostname
    return (host or "").lower()


class DomainRateLimiter:
    """Serialize and pace requests per domain."""

    def __init__(self, default_policy: DomainPolicy | None = None) -> None:
        self._default = default_policy or DomainPolicy()
        self._policies: dict[str, DomainPolicy] = {}
        self._semaphores: dict[str, asyncio.Semaphore] = {}
        self._last_request_at: dict[str, float] = defaultdict(float)
        self._locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    def set_policy(self, domain: str, policy: DomainPolicy) -> None:
        key = domain.lower()
        self._policies[key] = policy
        self._semaphores[key] = asyncio.Semaphore(policy.max_concurrency)

    def policy_for(self, domain: str) -> DomainPolicy:
        return self._policies.get(domain.lower(), self._default)

    def _semaphore(self, domain: str) -> asyncio.Semaphore:
        key = domain.lower()
        if key not in self._semaphores:
            policy = self.policy_for(key)
            self._semaphores[key] = asyncio.Semaphore(policy.max_concurrency)
        return self._semaphores[key]

    async def acquire(self, url: str) -> str:
        """Acquire domain slot and wait for min interval. Returns domain key."""
        domain = domain_from_url(url)
        if not domain:
            return ""

        policy = self.policy_for(domain)
        sem = self._semaphore(domain)
        await sem.acquire()
        try:
            async with self._locks[domain]:
                elapsed = time.monotonic() - self._last_request_at[domain]
                wait_for = policy.min_interval_seconds - elapsed
                if wait_for > 0:
                    await asyncio.sleep(wait_for)
                self._last_request_at[domain] = time.monotonic()
        except Exception:
            sem.release()
            raise
        return domain

    def release(self, domain: str) -> None:
        if not domain:
            return
        self._semaphore(domain).release()
