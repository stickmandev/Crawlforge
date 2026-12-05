"""Summary analytics endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from crawlforge.analytics.models import OperationsOverview
from crawlforge.api.dependencies import AuthDep, StateDep
from crawlforge.api.pagination import Page, paginate
from crawlforge.detection.models import DiagnosticEventRecord

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", response_model=OperationsOverview)
async def overview(
    state: StateDep,
    _: AuthDep,
    window_hours: Annotated[float, Query(gt=0, le=24 * 30)] = 24.0,
) -> OperationsOverview:
    return state.orchestrator.analytics.overview(window_hours=window_hours)


@router.get("/diagnostics/recent", response_model=Page[DiagnosticEventRecord])
async def recent_diagnostics(
    state: StateDep,
    _: AuthDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> Page[DiagnosticEventRecord]:
    items = state.diagnostics.store.recent(limit=limit)
    return paginate(items, offset=0, limit=limit)
