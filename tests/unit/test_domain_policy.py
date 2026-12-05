"""Unit tests for per-domain rate limiting."""

import asyncio
import time

import pytest

from crawlforge.orchestration.domain_policy import DomainPolicy, DomainRateLimiter, domain_from_url


def test_domain_from_url() -> None:
    assert domain_from_url("https://Example.COM/path") == "example.com"
    assert domain_from_url("not-a-url") == ""


@pytest.mark.asyncio
async def test_min_interval_enforced() -> None:
    limiter = DomainRateLimiter(DomainPolicy(max_concurrency=1, min_interval_seconds=0.05))
    started = time.perf_counter()
    d1 = await limiter.acquire("https://example.com/a")
    limiter.release(d1)
    d2 = await limiter.acquire("https://example.com/b")
    limiter.release(d2)
    elapsed = time.perf_counter() - started
    assert elapsed >= 0.05


@pytest.mark.asyncio
async def test_concurrency_limit() -> None:
    limiter = DomainRateLimiter(DomainPolicy(max_concurrency=1, min_interval_seconds=0))
    held = await limiter.acquire("https://limited.test/x")

    second = asyncio.create_task(limiter.acquire("https://limited.test/y"))
    await asyncio.sleep(0.05)
    assert not second.done()
    limiter.release(held)
    domain = await asyncio.wait_for(second, timeout=1)
    limiter.release(domain)
