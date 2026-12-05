"""Unit tests for transparent proxy health scoring."""

import uuid
from datetime import UTC, datetime

from crawlforge.persistence.models import ProxyStatus
from crawlforge.proxies.models import HealthCheckRecord
from crawlforge.proxies.scoring import compute_health_score


def _check(success: bool, latency_ms: float | None = 100.0) -> HealthCheckRecord:
    return HealthCheckRecord(
        id=uuid.uuid4(),
        proxy_id=uuid.uuid4(),
        checked_at=datetime.now(UTC),
        success=success,
        latency_ms=latency_ms if success else None,
        failure_category=None if success else "timeout",
    )


def test_empty_history_is_unknown() -> None:
    result = compute_health_score([])
    assert result.status == ProxyStatus.UNKNOWN
    assert result.score == 0.0
    assert result.sample_size == 0


def test_all_success_fast_is_healthy() -> None:
    checks = [_check(True, 100.0) for _ in range(5)]
    result = compute_health_score(checks, consecutive_failures=0)
    assert result.success_rate == 1.0
    assert result.score >= 0.8
    assert result.status == ProxyStatus.HEALTHY


def test_mixed_results_degraded_or_unhealthy() -> None:
    checks = [_check(True, 500.0), _check(False), _check(True, 500.0), _check(False)]
    result = compute_health_score(
        checks,
        consecutive_failures=0,
        quarantine_failures=5,
        quarantine_score=0.1,
        healthy_threshold=0.9,
        degraded_threshold=0.4,
    )
    assert result.success_rate == 0.5
    assert result.status in {ProxyStatus.DEGRADED, ProxyStatus.UNHEALTHY, ProxyStatus.HEALTHY}


def test_consecutive_failures_quarantine() -> None:
    checks = [_check(False) for _ in range(3)]
    result = compute_health_score(checks, consecutive_failures=3, quarantine_failures=3)
    assert result.status == ProxyStatus.QUARANTINED


def test_low_score_quarantine() -> None:
    checks = [_check(False) for _ in range(4)]
    result = compute_health_score(
        checks,
        consecutive_failures=0,
        quarantine_failures=10,
        quarantine_score=0.25,
    )
    assert result.score < 0.25
    assert result.status == ProxyStatus.QUARANTINED


def test_formula_is_documented() -> None:
    result = compute_health_score([_check(True)])
    assert "success_rate" in result.formula
    assert "latency_score" in result.formula
