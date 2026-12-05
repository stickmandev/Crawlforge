"""In-memory diagnostic event storage."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime

from crawlforge.detection.models import DiagnosticEventRecord


class DiagnosticStore:
    def __init__(self) -> None:
        self._by_job: dict[uuid.UUID, list[DiagnosticEventRecord]] = defaultdict(list)
        self._all: list[DiagnosticEventRecord] = []

    def add(self, event: DiagnosticEventRecord) -> DiagnosticEventRecord:
        self._by_job[event.job_id].append(event)
        self._all.append(event)
        return event

    def for_job(self, job_id: uuid.UUID) -> list[DiagnosticEventRecord]:
        return list(self._by_job.get(job_id, []))

    def recent(
        self,
        *,
        since: datetime | None = None,
        until: datetime | None = None,
        limit: int | None = None,
    ) -> list[DiagnosticEventRecord]:
        events = self._all
        if since is not None:
            events = [e for e in events if e.created_at >= since]
        if until is not None:
            events = [e for e in events if e.created_at <= until]
        ordered = sorted(events, key=lambda e: e.created_at, reverse=True)
        if limit is not None:
            return ordered[:limit]
        return ordered

    def clear(self) -> None:
        self._by_job.clear()
        self._all.clear()
