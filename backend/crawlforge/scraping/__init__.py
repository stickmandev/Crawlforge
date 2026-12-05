"""Scraping engines (HTTP and browser)."""

from crawlforge.scraping.browser import BrowserScrapeEngine
from crawlforge.scraping.http import HttpScrapeEngine
from crawlforge.scraping.models import (
    ExtractionConfig,
    OutcomeCategory,
    ScrapeRequest,
    ScrapeResult,
)
from crawlforge.scraping.protocol import ScrapeEngine

__all__ = [
    "BrowserScrapeEngine",
    "ExtractionConfig",
    "HttpScrapeEngine",
    "OutcomeCategory",
    "ScrapeEngine",
    "ScrapeRequest",
    "ScrapeResult",
]
