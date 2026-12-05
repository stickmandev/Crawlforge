"""Job management endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from crawlforge.api.dependencies import AuthDep, PageDep, StateDep
from crawlforge.api.pagination import Page, paginate
from crawlforge.api.schemas import JobCreateRequest
from crawlforge.detection.models import DiagnosticEventRecord
from crawlforge.orchestration.models import JobCreate, JobPublic, RequestEventRecord

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("", response_model=JobPublic, status_code=201)
async def create_job(
    payload: JobCreateRequest,
    state: StateDep,
    _: AuthDep,
) -> JobPublic:
    job = state.orchestrator.create_job(
        JobCreate(
            name=payload.name,
            target_url=payload.target_url,
            engine=payload.engine,
            headers=payload.headers,
            timeout_seconds=payload.timeout_seconds,
            extraction=payload.extraction,
            retry_policy=payload.retry_policy,
            idempotency_key=payload.idempotency_key,
            metadata=payload.metadata,
        )
    )
    if payload.start:
        job = await state.orchestrator.start_job(job.id)
    return job


@router.get("", response_model=Page[JobPublic])
async def list_jobs(
    state: StateDep,
    page: PageDep,
    _: AuthDep,
    status: Annotated[str | None, Query()] = None,
) -> Page[JobPublic]:
    jobs = state.orchestrator.list_jobs()
    if status:
        jobs = [j for j in jobs if j.status.value == status]
    return paginate(jobs, offset=page.offset, limit=page.limit)


@router.get("/{job_id}", response_model=JobPublic)
async def get_job(job_id: uuid.UUID, state: StateDep, _: AuthDep) -> JobPublic:
    return state.orchestrator.get_job(job_id)


@router.post("/{job_id}/start", response_model=JobPublic)
async def start_job(job_id: uuid.UUID, state: StateDep, _: AuthDep) -> JobPublic:
    return await state.orchestrator.start_job(job_id)


@router.post("/{job_id}/cancel", response_model=JobPublic)
async def cancel_job(job_id: uuid.UUID, state: StateDep, _: AuthDep) -> JobPublic:
    return await state.orchestrator.cancel_job(job_id)


@router.get("/{job_id}/events", response_model=Page[RequestEventRecord])
async def job_events(
    job_id: uuid.UUID,
    state: StateDep,
    page: PageDep,
    _: AuthDep,
) -> Page[RequestEventRecord]:
    events = state.orchestrator.job_events(job_id)
    return paginate(events, offset=page.offset, limit=page.limit)


@router.get("/{job_id}/diagnostics", response_model=Page[DiagnosticEventRecord])
async def job_diagnostics(
    job_id: uuid.UUID,
    state: StateDep,
    page: PageDep,
    _: AuthDep,
) -> Page[DiagnosticEventRecord]:
    items = state.orchestrator.job_diagnostics(job_id)
    return paginate(items, offset=page.offset, limit=page.limit)
