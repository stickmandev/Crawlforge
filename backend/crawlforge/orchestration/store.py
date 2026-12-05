"""In-memory job and request-event store."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from crawlforge.core.exceptions import NotFoundError, ValidationError
from crawlforge.orchestration.models import (
    TERMINAL_STATUSES,
    JobCreate,
    JobPublic,
    JobRecord,
    RequestEventRecord,
    to_public,
)
from crawlforge.persistence.models import JobEngine, JobStatus
from crawlforge.scraping.models import ExtractionConfig


class JobStore:
    """Process-local job repository used by the orchestrator."""

    def __init__(self) -> None:
        self._jobs: dict[uuid.UUID, JobRecord] = {}
        self._by_idempotency: dict[str, uuid.UUID] = {}
        self._events: dict[uuid.UUID, list[RequestEventRecord]] = {}

    def create(self, payload: JobCreate, *, default_retry: dict) -> JobRecord:
        if payload.idempotency_key:
            existing_id = self._by_idempotency.get(payload.idempotency_key)
            if existing_id is not None:
                existing = self._jobs[existing_id]
                if existing.status not in TERMINAL_STATUSES:
                    return existing

        configuration = {
            "headers": payload.headers,
            "timeout_seconds": payload.timeout_seconds,
            "extraction": payload.extraction.model_dump() if payload.extraction else None,
            "retry_policy": (
                payload.retry_policy.model_dump() if payload.retry_policy else default_retry
            ),
            "metadata": payload.metadata,
            "idempotency_key": payload.idempotency_key,
        }
        now = datetime.now(UTC)
        record = JobRecord(
            id=uuid.uuid4(),
            name=payload.name,
            target_url=payload.target_url,
            engine=JobEngine(payload.engine),
            status=JobStatus.PENDING,
            configuration=configuration,
            idempotency_key=payload.idempotency_key,
            created_at=now,
        )
        self._jobs[record.id] = record
        self._events[record.id] = []
        if payload.idempotency_key:
            self._by_idempotency[payload.idempotency_key] = record.id
        return record

    def get(self, job_id: uuid.UUID) -> JobRecord:
        record = self._jobs.get(job_id)
        if record is None:
            raise NotFoundError(f"Job not found: {job_id}", code="JOB_NOT_FOUND")
        return record

    def get_public(self, job_id: uuid.UUID) -> JobPublic:
        return to_public(self.get(job_id))

    def list_public(self) -> list[JobPublic]:
        records = sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)
        return [to_public(r) for r in records]

    def update(self, record: JobRecord) -> JobRecord:
        if record.id not in self._jobs:
            raise NotFoundError(f"Job not found: {record.id}", code="JOB_NOT_FOUND")
        self._jobs[record.id] = record
        return record

    def mark_status(self, job_id: uuid.UUID, status: JobStatus, **fields: object) -> JobRecord:
        record = self.get(job_id)
        if record.status in TERMINAL_STATUSES and status not in TERMINAL_STATUSES:
            raise ValidationError(
                f"Cannot transition terminal job {job_id} from {record.status} to {status}",
                code="INVALID_TRANSITION",
            )
        updates = {"status": status, **fields}
        updated = record.model_copy(update=updates)
        return self.update(updated)

    def add_event(self, event: RequestEventRecord) -> RequestEventRecord:
        self.get(event.job_id)
        self._events.setdefault(event.job_id, []).append(event)
        return event

    def events_for(self, job_id: uuid.UUID) -> list[RequestEventRecord]:
        self.get(job_id)
        return list(self._events.get(job_id, []))

    def running_jobs(self) -> list[JobRecord]:
        return [j for j in self._jobs.values() if j.status == JobStatus.RUNNING]

    def extraction_config(self, record: JobRecord) -> ExtractionConfig | None:
        raw = record.configuration.get("extraction")
        if not raw:
            return None
        return ExtractionConfig.model_validate(raw)
