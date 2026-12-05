"""Proxy management endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter

from crawlforge.api.dependencies import AuthDep, PageDep, StateDep
from crawlforge.api.pagination import Page, paginate
from crawlforge.api.schemas import ProxyCreateRequest
from crawlforge.proxies.models import (
    HealthCheckRecord,
    HealthScoreBreakdown,
    ProxyCreate,
    ProxyCredentials,
    ProxyPublic,
)

router = APIRouter(prefix="/proxies", tags=["proxies"])


@router.post("", response_model=ProxyPublic, status_code=201)
async def create_proxy(
    payload: ProxyCreateRequest,
    state: StateDep,
    _: AuthDep,
) -> ProxyPublic:
    credentials = None
    if payload.username or payload.password:
        credentials = ProxyCredentials(username=payload.username, password=payload.password)
    return state.proxies.add_proxy(
        ProxyCreate(
            name=payload.name,
            scheme=payload.scheme,
            host=payload.host,
            port=payload.port,
            enabled=payload.enabled,
            credentials=credentials,
        )
    )


@router.get("", response_model=Page[ProxyPublic])
async def list_proxies(state: StateDep, page: PageDep, _: AuthDep) -> Page[ProxyPublic]:
    return paginate(state.proxies.list_proxies(), offset=page.offset, limit=page.limit)


@router.get("/{proxy_id}", response_model=ProxyPublic)
async def get_proxy(proxy_id: uuid.UUID, state: StateDep, _: AuthDep) -> ProxyPublic:
    return state.proxies.get_proxy(proxy_id)


@router.delete("/{proxy_id}", status_code=204)
async def delete_proxy(proxy_id: uuid.UUID, state: StateDep, _: AuthDep) -> None:
    state.proxies.remove_proxy(proxy_id)


@router.get("/{proxy_id}/health", response_model=Page[HealthCheckRecord])
async def proxy_health_history(
    proxy_id: uuid.UUID,
    state: StateDep,
    page: PageDep,
    _: AuthDep,
) -> Page[HealthCheckRecord]:
    history = list(reversed(state.proxies.history(proxy_id)))
    return paginate(history, offset=page.offset, limit=page.limit)


@router.get("/{proxy_id}/score", response_model=HealthScoreBreakdown)
async def proxy_score(proxy_id: uuid.UUID, state: StateDep, _: AuthDep) -> HealthScoreBreakdown:
    return state.proxies.score_breakdown(proxy_id)


@router.post("/{proxy_id}/health-check", response_model=HealthCheckRecord)
async def run_proxy_health_check(
    proxy_id: uuid.UUID,
    state: StateDep,
    _: AuthDep,
) -> HealthCheckRecord:
    return await state.proxies.check_proxy(proxy_id)
