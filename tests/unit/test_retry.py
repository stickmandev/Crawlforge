"""Unit tests for retry decisions and backoff."""

import random

from crawlforge.orchestration.models import RetryPolicy
from crawlforge.orchestration.retry import (
    compute_backoff_seconds,
    is_retryable,
    should_retry,
)
from crawlforge.scraping.models import OutcomeCategory


def test_access_restrictions_never_retryable() -> None:
    assert is_retryable(OutcomeCategory.HTTP_CLIENT_ERROR, status_code=403) is False
    assert is_retryable(OutcomeCategory.TIMEOUT, status_code=429) is False
    assert is_retryable(OutcomeCategory.NETWORK_ERROR, status_code=401) is False


def test_transient_outcomes_retryable() -> None:
    assert is_retryable(OutcomeCategory.TIMEOUT) is True
    assert is_retryable(OutcomeCategory.NETWORK_ERROR) is True
    assert is_retryable(OutcomeCategory.HTTP_SERVER_ERROR, status_code=503) is True


def test_success_and_invalid_not_retryable() -> None:
    assert is_retryable(OutcomeCategory.SUCCESS) is False
    assert is_retryable(OutcomeCategory.INVALID_URL) is False
    assert is_retryable(OutcomeCategory.BLOCKED_URL) is False


def test_bounded_retries() -> None:
    policy = RetryPolicy(max_retries=2)
    assert should_retry(
        outcome=OutcomeCategory.TIMEOUT,
        status_code=None,
        attempt_count=1,
        policy=policy,
    )
    assert should_retry(
        outcome=OutcomeCategory.TIMEOUT,
        status_code=None,
        attempt_count=2,
        policy=policy,
    )
    assert (
        should_retry(
            outcome=OutcomeCategory.TIMEOUT,
            status_code=None,
            attempt_count=3,
            policy=policy,
        )
        is False
    )


def test_backoff_exponential_with_deterministic_jitter() -> None:
    policy = RetryPolicy(base_delay_seconds=1.0, max_delay_seconds=10.0, jitter_ratio=0.0)
    assert compute_backoff_seconds(1, policy) == 1.0
    assert compute_backoff_seconds(2, policy) == 2.0
    assert compute_backoff_seconds(3, policy) == 4.0

    policy_capped = RetryPolicy(base_delay_seconds=1.0, max_delay_seconds=3.0, jitter_ratio=0.0)
    assert compute_backoff_seconds(5, policy_capped) == 3.0

    rng = random.Random(42)
    jittered = compute_backoff_seconds(
        1,
        RetryPolicy(base_delay_seconds=1.0, max_delay_seconds=10.0, jitter_ratio=0.5),
        rng=rng,
    )
    assert 0.5 <= jittered <= 1.5
