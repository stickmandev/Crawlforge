"""Unit tests for the health endpoint."""

import pytest
from httpx import AsyncClient

from crawlforge import __version__


@pytest.mark.asyncio
async def test_health_returns_ok(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["version"] == __version__
    assert payload["app"] == "CrawlForge"
    assert payload["environment"] == "test"
