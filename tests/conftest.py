"""Shared pytest fixtures."""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Ensure test env before Settings are constructed.
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("LOG_LEVEL", "WARNING")
os.environ.setdefault("LOG_JSON", "false")
os.environ.setdefault("ALLOW_PRIVATE_NETWORKS", "true")
os.environ.setdefault(
    "DATABASE_URL",
    "sqlite+aiosqlite:///:memory:",
)

from crawlforge.api.state import reset_state  # noqa: E402
from crawlforge.core.config import clear_settings_cache, get_settings  # noqa: E402
from crawlforge.main import create_app  # noqa: E402
from crawlforge.persistence import models as _models  # noqa: E402, F401
from crawlforge.persistence.database import Base, reset_db_state  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_settings() -> Generator[None, None, None]:
    clear_settings_cache()
    reset_db_state()
    reset_state()
    yield
    clear_settings_cache()
    reset_db_state()
    reset_state()


@pytest.fixture
def settings():
    clear_settings_cache()
    return get_settings()


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """In-memory SQLite session with schema created for each test."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
        await session.rollback()

    await engine.dispose()


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
