"""Unit tests for diagnostics service storage."""

import uuid

from crawlforge.detection import DiagnosticCategory, DiagnosticsService
from crawlforge.scraping.models import OutcomeCategory, ScrapeResult


def test_record_skips_success_by_default() -> None:
    service = DiagnosticsService()
    result = ScrapeResult(
        engine="http",
        requested_url="https://example.com",
        status_code=200,
        outcome=OutcomeCategory.SUCCESS,
        duration_ms=1,
        body_text="ok",
    )
    created = service.record_for_result(job_id=uuid.uuid4(), result=result)
    assert created == []


def test_record_persists_failure_diagnostics() -> None:
    service = DiagnosticsService()
    job_id = uuid.uuid4()
    event_id = uuid.uuid4()
    result = ScrapeResult(
        engine="http",
        requested_url="https://example.com",
        status_code=429,
        outcome=OutcomeCategory.HTTP_CLIENT_ERROR,
        duration_ms=12,
    )
    created = service.record_for_result(
        job_id=job_id,
        result=result,
        request_event_id=event_id,
    )
    assert len(created) == 1
    assert created[0].category == DiagnosticCategory.RATE_LIMITED
    assert created[0].request_event_id == event_id
    assert service.store.for_job(job_id)[0].confidence >= 0.9
