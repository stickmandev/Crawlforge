"""Unit tests for the HTTPX scrape engine against a controlled ASGI app."""

from __future__ import annotations

import httpx
import pytest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from starlette.routing import Route

from crawlforge.scraping.http import HttpScrapeEngine
from crawlforge.scraping.models import ExtractionConfig, OutcomeCategory, ScrapeRequest


async def _ok(request: Request) -> Response:
    return HTMLResponse(
        "<html><body><h1 id='t'>ok</h1></body></html>",
        headers={"X-Test": "1"},
    )


async def _not_found(request: Request) -> Response:
    return PlainTextResponse("missing", status_code=404)


async def _server_error(request: Request) -> Response:
    return JSONResponse({"error": "boom"}, status_code=503)


async def _echo_headers(request: Request) -> Response:
    return JSONResponse({"ua": request.headers.get("user-agent")})


def _app() -> Starlette:
    return Starlette(
        routes=[
            Route("/ok", _ok),
            Route("/missing", _not_found),
            Route("/fail", _server_error),
            Route("/echo", _echo_headers),
        ]
    )


@pytest.fixture
async def transport() -> httpx.ASGITransport:
    return httpx.ASGITransport(app=_app())


@pytest.mark.asyncio
async def test_http_success_with_extraction(transport: httpx.ASGITransport) -> None:
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        engine = HttpScrapeEngine(allow_private_networks=True, client=client)
        result = await engine.scrape(
            ScrapeRequest(
                url="http://testserver/ok",
                extraction=ExtractionConfig(
                    css_selectors={"title": "#t"},
                    include_body_text=True,
                    max_body_chars=200,
                ),
            )
        )

    assert result.ok
    assert result.engine == "http"
    assert result.status_code == 200
    assert result.outcome == OutcomeCategory.SUCCESS
    assert result.extracted["title"] == "ok"
    assert result.body_text is not None
    assert result.response_headers.get("x-test") == "1"
    assert result.duration_ms >= 0


@pytest.mark.asyncio
async def test_http_client_error(transport: httpx.ASGITransport) -> None:
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        engine = HttpScrapeEngine(allow_private_networks=True, client=client)
        result = await engine.scrape(ScrapeRequest(url="http://testserver/missing"))

    assert result.ok is False
    assert result.status_code == 404
    assert result.outcome == OutcomeCategory.HTTP_CLIENT_ERROR


@pytest.mark.asyncio
async def test_http_server_error(transport: httpx.ASGITransport) -> None:
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        engine = HttpScrapeEngine(allow_private_networks=True, client=client)
        result = await engine.scrape(ScrapeRequest(url="http://testserver/fail"))

    assert result.status_code == 503
    assert result.outcome == OutcomeCategory.HTTP_SERVER_ERROR


@pytest.mark.asyncio
async def test_http_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("simulated timeout", request=request)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        engine = HttpScrapeEngine(allow_private_networks=True, client=client)
        result = await engine.scrape(
            ScrapeRequest(url="http://testserver/slow", timeout_seconds=0.1)
        )

    assert result.outcome == OutcomeCategory.TIMEOUT
    assert result.error_message
    assert result.metadata["exception_type"] == "ReadTimeout"


@pytest.mark.asyncio
async def test_http_network_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("simulated connect failure", request=request)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        engine = HttpScrapeEngine(allow_private_networks=True, client=client)
        result = await engine.scrape(ScrapeRequest(url="http://testserver/ok"))

    assert result.outcome == OutcomeCategory.NETWORK_ERROR
    assert "connect" in (result.error_message or "").lower()


@pytest.mark.asyncio
async def test_http_blocked_private_url_by_default(transport: httpx.ASGITransport) -> None:
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        engine = HttpScrapeEngine(allow_private_networks=False, client=client)
        result = await engine.scrape(ScrapeRequest(url="http://127.0.0.1/ok"))

    assert result.outcome == OutcomeCategory.BLOCKED_URL
    assert result.status_code is None


@pytest.mark.asyncio
async def test_http_invalid_scheme() -> None:
    engine = HttpScrapeEngine(allow_private_networks=True)
    result = await engine.scrape(ScrapeRequest(url="file:///etc/passwd"))
    assert result.outcome == OutcomeCategory.INVALID_URL


@pytest.mark.asyncio
async def test_http_custom_headers(transport: httpx.ASGITransport) -> None:
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        engine = HttpScrapeEngine(allow_private_networks=True, client=client)
        result = await engine.scrape(
            ScrapeRequest(
                url="http://testserver/echo",
                headers={"User-Agent": "CrawlForgeTest/1.0"},
                extraction=ExtractionConfig(include_body_text=True),
            )
        )

    assert result.status_code == 200
    assert result.body_text is not None
    assert "CrawlForgeTest/1.0" in result.body_text
