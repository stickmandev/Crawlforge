"""Controlled browser engine tests against a local static HTML fixture."""

from __future__ import annotations

from pathlib import Path

import pytest

from crawlforge.scraping.browser import BrowserScrapeEngine
from crawlforge.scraping.models import ExtractionConfig, OutcomeCategory, ScrapeRequest

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "sample_page.html"


def _playwright_available() -> bool:
    try:
        import playwright  # noqa: F401
    except ImportError:
        return False
    return True


pytestmark = pytest.mark.skipif(
    not _playwright_available(),
    reason="Playwright is not installed",
)


@pytest.mark.asyncio
async def test_browser_rejects_file_scheme() -> None:
    engine = BrowserScrapeEngine(allow_private_networks=True, headless=True)
    result = await engine.scrape(ScrapeRequest(url=FIXTURE.as_uri()))
    assert result.outcome == OutcomeCategory.INVALID_URL


@pytest.mark.asyncio
async def test_browser_http_fixture_page(tmp_path: Path) -> None:
    """Serve the fixture over a local HTTP server so SSRF policy can allow it."""
    import threading
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

    html = FIXTURE.read_text(encoding="utf-8")
    page = tmp_path / "index.html"
    page.write_text(html, encoding="utf-8")

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            super().__init__(*args, directory=str(tmp_path), **kwargs)

        def log_message(self, format: str, *args) -> None:  # noqa: A003
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        engine = BrowserScrapeEngine(allow_private_networks=True, headless=True)
        result = await engine.scrape(
            ScrapeRequest(
                url=f"http://127.0.0.1:{port}/index.html",
                timeout_seconds=20,
                extraction=ExtractionConfig(
                    css_selectors={
                        "title": "#title",
                        "dynamic": "#dynamic",
                    },
                    attribute_selectors={"docs_href": ("#docs", "href")},
                    include_body_text=True,
                    max_body_chars=5_000,
                ),
            )
        )
    finally:
        server.shutdown()
        server.server_close()

    assert result.engine == "browser"
    assert result.outcome == OutcomeCategory.SUCCESS
    assert result.status_code == 200
    assert result.extracted["title"] == "Hello from fixture"
    assert result.extracted["dynamic"] == "rendered-by-js"
    assert result.extracted["docs_href"] == "/docs"
    assert result.body_text is not None
    assert result.duration_ms >= 0


@pytest.mark.asyncio
async def test_browser_blocks_private_by_default() -> None:
    engine = BrowserScrapeEngine(allow_private_networks=False, headless=True)
    result = await engine.scrape(ScrapeRequest(url="http://127.0.0.1:9/"))
    assert result.outcome == OutcomeCategory.BLOCKED_URL
