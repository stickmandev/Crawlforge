"""Scraping engine protocol."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from crawlforge.scraping.models import ScrapeRequest, ScrapeResult


@runtime_checkable
class ScrapeEngine(Protocol):
    """Common interface implemented by HTTP and browser adapters."""

    name: str

    async def scrape(self, request: ScrapeRequest) -> ScrapeResult:
        """Execute a scrape and return a structured result (never raises for network failures)."""
        ...
