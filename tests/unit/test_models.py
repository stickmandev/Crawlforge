"""Unit tests for ORM models using in-memory SQLite."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from crawlforge.persistence.models import (
    DiagnosticEvent,
    Job,
    JobEngine,
    JobStatus,
    Proxy,
    ProxyHealthCheck,
    ProxyStatus,
    RequestEvent,
)


@pytest.mark.asyncio
async def test_create_and_read_job(db_session: AsyncSession) -> None:
    job = Job(
        name="example-job",
        target_url="https://example.com",
        engine=JobEngine.HTTP,
        status=JobStatus.PENDING,
        configuration={"timeout": 10},
    )
    db_session.add(job)
    await db_session.commit()
    await db_session.refresh(job)

    result = await db_session.scalar(select(Job).where(Job.id == job.id))
    assert result is not None
    assert result.name == "example-job"
    assert result.engine == JobEngine.HTTP
    assert result.status == JobStatus.PENDING
    assert result.configuration == {"timeout": 10}
    assert isinstance(result.id, uuid.UUID)


@pytest.mark.asyncio
async def test_proxy_and_health_check(db_session: AsyncSession) -> None:
    proxy = Proxy(
        name="proxy-1",
        scheme="http",
        host="127.0.0.1",
        port=8080,
        enabled=True,
        status=ProxyStatus.UNKNOWN,
    )
    db_session.add(proxy)
    await db_session.flush()

    check = ProxyHealthCheck(
        proxy_id=proxy.id,
        success=True,
        latency_ms=42.5,
        details={"endpoint": "https://example.com/health"},
    )
    db_session.add(check)
    await db_session.commit()

    loaded = await db_session.scalar(select(Proxy).where(Proxy.name == "proxy-1"))
    assert loaded is not None
    assert loaded.port == 8080

    checks = (
        await db_session.scalars(
            select(ProxyHealthCheck).where(ProxyHealthCheck.proxy_id == proxy.id)
        )
    ).all()
    assert len(checks) == 1
    assert checks[0].success is True
    assert checks[0].latency_ms == 42.5


@pytest.mark.asyncio
async def test_request_and_diagnostic_events(db_session: AsyncSession) -> None:
    job = Job(
        name="diag-job",
        target_url="https://example.com/page",
        engine=JobEngine.BROWSER,
        status=JobStatus.RUNNING,
    )
    db_session.add(job)
    await db_session.flush()

    event = RequestEvent(
        job_id=job.id,
        requested_url="https://example.com/page",
        status_code=403,
        outcome_category="access_denied",
        duration_ms=120.0,
        event_metadata={"headers_sample": ["cf-ray"]},
    )
    db_session.add(event)
    await db_session.flush()

    diagnostic = DiagnosticEvent(
        job_id=job.id,
        request_event_id=event.id,
        category="access_denied",
        confidence=0.85,
        evidence_summary="HTTP 403 with challenge-related header hints",
    )
    db_session.add(diagnostic)
    await db_session.commit()

    loaded_diag = await db_session.scalar(
        select(DiagnosticEvent).where(DiagnosticEvent.job_id == job.id)
    )
    assert loaded_diag is not None
    assert loaded_diag.category == "access_denied"
    assert loaded_diag.confidence == 0.85
    assert loaded_diag.request_event_id == event.id
