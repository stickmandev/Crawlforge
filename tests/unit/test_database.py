"""Unit tests for database helpers."""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from crawlforge.core.config import Settings
from crawlforge.persistence.database import (
    get_async_session,
    get_engine,
    get_session_factory,
    init_db,
    reset_db_state,
)


@pytest.mark.asyncio
async def test_engine_and_session_factory_use_sqlite(settings: Settings) -> None:
    reset_db_state()
    test_settings = Settings(
        APP_ENV="test",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
    )
    engine = get_engine(test_settings)
    factory = get_session_factory(test_settings)

    async with factory() as session:
        assert isinstance(session, AsyncSession)
        result = await session.execute(text("SELECT 1"))
        assert result.scalar_one() == 1

    await engine.dispose()
    reset_db_state()


@pytest.mark.asyncio
async def test_init_db_creates_tables() -> None:
    reset_db_state()
    test_settings = Settings(
        APP_ENV="test",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
    )
    await init_db(test_settings)
    engine = get_engine(test_settings)
    async with engine.connect() as conn:
        result = await conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='jobs'")
        )
        assert result.scalar_one() == "jobs"
    await engine.dispose()
    reset_db_state()


@pytest.mark.asyncio
async def test_get_async_session_commits() -> None:
    reset_db_state()
    test_settings = Settings(
        APP_ENV="test",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
    )
    engine = get_engine(test_settings)
    get_session_factory(test_settings)
    await init_db(test_settings)

    agen = get_async_session()
    session = await agen.__anext__()
    assert isinstance(session, AsyncSession)
    await agen.aclose()
    await engine.dispose()
    reset_db_state()
