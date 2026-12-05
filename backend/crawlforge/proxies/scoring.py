"""Transparent proxy health scoring."""

from __future__ import annotations

from collections.abc import Sequence

from crawlforge.persistence.models import ProxyStatus
from crawlforge.proxies.models import HealthCheckRecord, HealthScoreBreakdown


def compute_health_score(
    checks: Sequence[HealthCheckRecord],
    *,
    consecutive_failures: int = 0,
    success_weight: float = 0.7,
    latency_weight: float = 0.3,
    latency_budget_ms: float = 2000.0,
    healthy_threshold: float = 0.8,
    degraded_threshold: float = 0.5,
    quarantine_failures: int = 3,
    quarantine_score: float = 0.25,
) -> HealthScoreBreakdown:
    """Compute a health score from recent check history.

    Formula:
      success_rate = successes / sample_size  (0 when empty)
      latency_score = max(0, 1 - avg_successful_latency_ms / latency_budget_ms)
      score = success_rate * success_weight + latency_score * latency_weight

    Status rules (evaluated in order):
      - QUARANTINED if consecutive_failures >= quarantine_failures or score < quarantine_score
        (when sample_size > 0)
      - UNKNOWN if sample_size == 0
      - HEALTHY if score >= healthy_threshold
      - DEGRADED if score >= degraded_threshold
      - UNHEALTHY otherwise
    """
    sample_size = len(checks)
    if sample_size == 0:
        return HealthScoreBreakdown(
            score=0.0,
            success_rate=0.0,
            latency_score=0.0,
            sample_size=0,
            consecutive_failures=consecutive_failures,
            status=ProxyStatus.UNKNOWN,
        )

    successes = [c for c in checks if c.success]
    success_rate = len(successes) / sample_size

    latencies = [c.latency_ms for c in successes if c.latency_ms is not None]
    if latencies and latency_budget_ms > 0:
        avg_latency = sum(latencies) / len(latencies)
        latency_score = max(0.0, 1.0 - (avg_latency / latency_budget_ms))
    else:
        latency_score = 0.0 if not successes else 1.0

    score = round(success_rate * success_weight + latency_score * latency_weight, 4)

    if consecutive_failures >= quarantine_failures or score < quarantine_score:
        status = ProxyStatus.QUARANTINED
    elif score >= healthy_threshold:
        status = ProxyStatus.HEALTHY
    elif score >= degraded_threshold:
        status = ProxyStatus.DEGRADED
    else:
        status = ProxyStatus.UNHEALTHY

    return HealthScoreBreakdown(
        score=score,
        success_rate=round(success_rate, 4),
        latency_score=round(latency_score, 4),
        sample_size=sample_size,
        consecutive_failures=consecutive_failures,
        status=status,
    )
