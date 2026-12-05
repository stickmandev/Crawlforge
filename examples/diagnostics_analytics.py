"""Classify scrape outcomes and print an operations overview.

Usage:

    PYTHONPATH=backend python examples/diagnostics_analytics.py
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime

from crawlforge.analytics import AnalyticsService
from crawlforge.core.config import Settings
from crawlforge.detection import DiagnosticsService
from crawlforge.orchestration.models import JobCreate, RequestEventRecord
from crawlforge.orchestration.store import JobStore
from crawlforge.persistence.models import JobStatus
from crawlforge.proxies import ProxyCreate, ProxyManager
from crawlforge.scraping.models import OutcomeCategory, ScrapeResult


async def main() -> None:
    store = JobStore()
    diagnostics = DiagnosticsService()
    proxies = ProxyManager(settings=Settings(APP_ENV="development"))
    proxies.add_proxy(ProxyCreate(name="demo-proxy", host="10.0.0.8", port=8080))

    job = store.create(
        JobCreate(name="denied-job", target_url="https://example.com/private"),
        default_retry={
            "max_retries": 0,
            "base_delay_seconds": 0.1,
            "max_delay_seconds": 1,
            "jitter_ratio": 0,
        },
    )
    now = datetime.now(UTC)
    store.mark_status(
        job.id,
        JobStatus.FAILED,
        started_at=now,
        completed_at=now,
        attempt_count=1,
        error_summary="access denied",
    )

    result = ScrapeResult(
        engine="http",
        requested_url=job.target_url,
        status_code=403,
        outcome=OutcomeCategory.HTTP_CLIENT_ERROR,
        duration_ms=22,
        body_text="<html>captcha challenge-platform</html>",
        error_message="forbidden",
    )
    event = RequestEventRecord(
        id=uuid.uuid4(),
        job_id=job.id,
        requested_url=job.target_url,
        status_code=403,
        outcome_category="http_client_error",
        duration_ms=22,
        created_at=now,
    )
    store.add_event(event)
    created = diagnostics.record_for_result(
        job_id=job.id,
        result=result,
        request_event_id=event.id,
    )

    print("diagnostics:")
    for item in created:
        print(item.model_dump_json(indent=2))

    overview = AnalyticsService(
        job_store=store,
        diagnostic_store=diagnostics.store,
        proxy_manager=proxies,
    ).overview(window_hours=1)
    print("overview:")
    print(overview.model_dump_json(indent=2))


if __name__ == "__main__":
    asyncio.run(main())
