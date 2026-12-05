"""Health and readiness endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from crawlforge import __version__
from crawlforge.api.dependencies import StateDep, settings_dep
from crawlforge.core.config import Settings

router = APIRouter(tags=["health"])

SettingsDep = Annotated[Settings, Depends(settings_dep)]


class HealthResponse(BaseModel):
    status: str
    version: str
    app: str
    environment: str


class ReadyResponse(BaseModel):
    status: str
    workers_started: bool
    queue_size: int


@router.get("/health", response_model=HealthResponse)
async def health(settings: SettingsDep) -> HealthResponse:
    """Liveness probe — process is up and configuration loaded."""
    return HealthResponse(
        status="ok",
        version=__version__,
        app=settings.app_name,
        environment=settings.app_env,
    )


@router.get("/ready", response_model=ReadyResponse)
async def ready(state: StateDep) -> ReadyResponse:
    """Readiness probe — orchestrator workers are running."""
    return ReadyResponse(
        status="ok" if state.started else "starting",
        workers_started=state.started,
        queue_size=state.orchestrator.queue.qsize(),
    )
