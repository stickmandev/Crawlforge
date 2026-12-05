"""Shared FastAPI dependencies."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, HTTPException, Query

from crawlforge.api.pagination import PageParams
from crawlforge.api.state import AppState, get_state
from crawlforge.core.config import Settings


def state_dep() -> AppState:
    return get_state()


def settings_dep(state: Annotated[AppState, Depends(state_dep)]) -> Settings:
    return state.settings


def page_params(
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> PageParams:
    return PageParams(offset=offset, limit=limit)


async def optional_api_key(
    state: Annotated[AppState, Depends(state_dep)],
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> None:
    """If API_KEY is configured, require matching X-API-Key header.

    Local development without API_KEY remains open for trusted environments only.
    """
    expected = state.settings.api_key
    if not expected:
        return
    if x_api_key != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


StateDep = Annotated[AppState, Depends(state_dep)]
SettingsDep = Annotated[Settings, Depends(settings_dep)]
PageDep = Annotated[PageParams, Depends(page_params)]
AuthDep = Annotated[None, Depends(optional_api_key)]
