"""Create diagnostic events from scrape outcomes."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from crawlforge.detection.classifiers import classify_scrape_result
from crawlforge.detection.models import DiagnosticCategory, DiagnosticEventRecord, DiagnosticFinding
from crawlforge.detection.store import DiagnosticStore
from crawlforge.scraping.models import ScrapeResult


class DiagnosticsService:
    """Classify scrape results and persist diagnostic events."""

    def __init__(self, store: DiagnosticStore | None = None) -> None:
        self.store = store or DiagnosticStore()

    def classify(self, result: ScrapeResult) -> list[DiagnosticFinding]:
        return classify_scrape_result(result)

    def record_for_result(
        self,
        *,
        job_id: uuid.UUID,
        result: ScrapeResult,
        request_event_id: uuid.UUID | None = None,
        include_success: bool = False,
    ) -> list[DiagnosticEventRecord]:
        findings = self.classify(result)
        created: list[DiagnosticEventRecord] = []
        for finding in findings:
            if finding.category == DiagnosticCategory.SUCCESS and not include_success:
                continue
            event = DiagnosticEventRecord(
                id=uuid.uuid4(),
                job_id=job_id,
                request_event_id=request_event_id,
                category=finding.category,
                confidence=finding.confidence,
                evidence_summary=finding.evidence_summary,
                evidence=finding.evidence,
                suggested_next_step=finding.suggested_next_step,
                created_at=datetime.now(UTC),
            )
            self.store.add(event)
            created.append(event)
        return created
