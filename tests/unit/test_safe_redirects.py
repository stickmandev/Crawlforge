"""SSRF tests for redirect hop validation."""

from __future__ import annotations

import httpx
import pytest

from crawlforge.scraping.http import HttpScrapeEngine
from crawlforge.scraping.models import ExtractionConfig, OutcomeCategory, ScrapeRequest
from crawlforge.scraping.url_safety import validate_scrape_url


def test_blocks_link_local_metadata_ip() -> None:
    result = validate_scrape_url("http://169.254.169.254/latest/meta-data/", resolve_dns=False)
    assert result.ok is False
    assert result.outcome == OutcomeCategory.BLOCKED_URL


def test_blocks_ipv4_mapped_private() -> None:
    result = validate_scrape_url("http://[::ffff:10.0.0.1]/", resolve_dns=False)
    assert result.ok is False
    assert result.outcome == OutcomeCategory.BLOCKED_URL


@pytest.mark.asyncio
async def test_redirect_to_private_ip_is_blocked() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/start":
            return httpx.Response(302, headers={"Location": "http://127.0.0.1/secret"})
        return httpx.Response(200, text="should-not-reach")

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        engine = HttpScrapeEngine(
            allow_private_networks=False,
            resolve_dns=False,
            client=client,
            max_redirects=3,
        )
        result = await engine.scrape(ScrapeRequest(url="https://example.com/start"))

    assert result.outcome == OutcomeCategory.BLOCKED_URL
    assert "Redirect blocked" in (result.error_message or "")
    assert "127.0.0.1" in str(result.metadata.get("blocked_redirect_url"))


@pytest.mark.asyncio
async def test_safe_redirect_is_followed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/start":
            return httpx.Response(302, headers={"Location": "/done"})
        if request.url.path == "/done":
            return httpx.Response(200, text="<html><body id='ok'>done</body></html>")
        return httpx.Response(404, text="missing")

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        engine = HttpScrapeEngine(allow_private_networks=True, client=client, max_redirects=3)
        result = await engine.scrape(
            ScrapeRequest(
                url="https://example.com/start",
                extraction=ExtractionConfig(css_selectors={"body": "body"}),
            )
        )

    assert result.ok
    assert result.status_code == 200
    assert result.extracted.get("body") == "done"
    assert len(result.metadata.get("redirect_hops", [])) >= 2
