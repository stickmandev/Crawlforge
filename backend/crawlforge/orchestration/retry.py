"""Bounded retry decisions and exponential backoff with jitter."""

from __future__ import annotations

import random

from crawlforge.orchestration.models import RetryPolicy
from crawlforge.scraping.models import OutcomeCategory

# Outcomes that must not be retried (access restrictions / client policy / success).
NON_RETRYABLE = frozenset(
    {
        OutcomeCategory.SUCCESS,
        OutcomeCategory.HTTP_CLIENT_ERROR,  # includes 403/429 style client failures
        OutcomeCategory.INVALID_URL,
        OutcomeCategory.BLOCKED_URL,
        OutcomeCategory.EXTRACTION_ERROR,
    }
)

RETRYABLE = frozenset(
    {
        OutcomeCategory.TIMEOUT,
        OutcomeCategory.NETWORK_ERROR,
        OutcomeCategory.HTTP_SERVER_ERROR,
        OutcomeCategory.BROWSER_ERROR,
    }
)


def is_retryable(outcome: OutcomeCategory, *, status_code: int | None = None) -> bool:
    """Return whether another attempt is allowed for this outcome.

    Explicit access restrictions (403) and rate limits (429) are never retried,
    even if somehow classified differently.
    """
    if status_code in {403, 401, 429, 451}:
        return False
    if outcome in NON_RETRYABLE:
        return False
    return outcome in RETRYABLE


def compute_backoff_seconds(
    attempt: int,
    policy: RetryPolicy,
    *,
    rng: random.Random | None = None,
) -> float:
    """Exponential backoff with jitter for the given 0-based retry attempt index.

    ``attempt`` is the number of failures so far (1 after first failure).
    """
    if attempt < 1:
        return 0.0
    expo = policy.base_delay_seconds * (2 ** (attempt - 1))
    delay = min(expo, policy.max_delay_seconds)
    if policy.jitter_ratio <= 0:
        return delay
    generator = rng or random.Random()
    jitter = delay * policy.jitter_ratio
    return max(0.0, delay + generator.uniform(-jitter, jitter))


def should_retry(
    *,
    outcome: OutcomeCategory,
    status_code: int | None,
    attempt_count: int,
    policy: RetryPolicy,
) -> bool:
    """Bounded retry gate: retryable outcome and attempts remaining."""
    if attempt_count > policy.max_retries:
        return False
    # attempt_count is total tries so far; retries remaining = max_retries - (attempt_count - 1)
    failures = max(0, attempt_count - 1)
    if failures >= policy.max_retries:
        return False
    return is_retryable(outcome, status_code=status_code)
