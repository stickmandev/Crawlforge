"""Application-layer job use cases."""

from __future__ import annotations

import uuid

from crawlforge.orchestration.models import JobCreate, JobPublic, RequestEventRecord
from crawlforge.orchestration.orchestrator import JobOrchestrator


class JobService:
    def __init__(self, orchestrator: JobOrchestrator) -> None:
        self._orchestrator = orchestrator

    @property
    def orchestrator(self) -> JobOrchestrator:
        return self._orchestrator

    def create(self, payload: JobCreate) -> JobPublic:
        return self._orchestrator.create_job(payload)

    async def start(self, job_id: uuid.UUID) -> JobPublic:
        return await self._orchestrator.start_job(job_id)

    async def cancel(self, job_id: uuid.UUID) -> JobPublic:
        return await self._orchestrator.cancel_job(job_id)

    def get(self, job_id: uuid.UUID) -> JobPublic:
        return self._orchestrator.get_job(job_id)

    def list(self) -> list[JobPublic]:
        return self._orchestrator.list_jobs()

    def events(self, job_id: uuid.UUID) -> list[RequestEventRecord]:
        return self._orchestrator.job_events(job_id)
