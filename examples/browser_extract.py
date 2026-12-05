"""Run a controlled browser extraction against a local static page.

Requires Playwright browsers:

    pip install -e ".[dev]"
    playwright install chromium

Usage:

    python examples/browser_extract.py
"""

from __future__ import annotations

import asyncio
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from crawlforge.scraping import BrowserScrapeEngine, ExtractionConfig, ScrapeRequest

FIXTURE = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "sample_page.html"


async def main() -> None:
    tmp_dir = Path(__file__).resolve().parent / ".browser_example"
    tmp_dir.mkdir(exist_ok=True)
    target = tmp_dir / "index.html"
    target.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            super().__init__(*args, directory=str(tmp_dir), **kwargs)

        def log_message(self, format: str, *args) -> None:  # noqa: A003
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        engine = BrowserScrapeEngine(allow_private_networks=True)
        result = await engine.scrape(
            ScrapeRequest(
                url=f"http://127.0.0.1:{port}/index.html",
                extraction=ExtractionConfig(
                    css_selectors={"title": "#title", "dynamic": "#dynamic"},
                ),
            )
        )
    finally:
        server.shutdown()
        server.server_close()

    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    asyncio.run(main())
