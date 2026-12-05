"""Run a controlled HTTP extraction against a tiny local ASGI app.

Usage (from repo root, with backend venv active):

    python examples/http_extract.py
"""

from __future__ import annotations

import asyncio

import httpx
from starlette.applications import Starlette
from starlette.responses import HTMLResponse
from starlette.routing import Route

from crawlforge.scraping import ExtractionConfig, HttpScrapeEngine, ScrapeRequest


async def home(_: object) -> HTMLResponse:
    return HTMLResponse(
        """
        <html>
          <body>
            <h1 id="product">CrawlForge Example</h1>
            <span class="price">0.00</span>
          </body>
        </html>
        """
    )


async def main() -> None:
    app = Starlette(routes=[Route("/", home)])
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://local.test") as client:
        engine = HttpScrapeEngine(allow_private_networks=True, client=client)
        result = await engine.scrape(
            ScrapeRequest(
                url="http://local.test/",
                extraction=ExtractionConfig(
                    css_selectors={
                        "product": "#product",
                        "price": ".price",
                    }
                ),
            )
        )

    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    asyncio.run(main())
