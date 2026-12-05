"""Unit tests for scrape request/result models and engine protocol."""

import pytest
from pydantic import ValidationError

from crawlforge.scraping import (
    BrowserScrapeEngine,
    HttpScrapeEngine,
    OutcomeCategory,
    ScrapeEngine,
    ScrapeRequest,
    ScrapeResult,
)


def test_scrape_request_rejects_blank_url() -> None:
    with pytest.raises(ValidationError):
        ScrapeRequest(url="   ")


def test_scrape_result_ok_property() -> None:
    ok = ScrapeResult(
        engine="http",
        requested_url="https://example.com",
        outcome=OutcomeCategory.SUCCESS,
        duration_ms=1.0,
    )
    bad = ScrapeResult(
        engine="http",
        requested_url="https://example.com",
        outcome=OutcomeCategory.TIMEOUT,
        duration_ms=1.0,
    )
    assert ok.ok is True
    assert bad.ok is False


def test_engines_match_protocol() -> None:
    assert isinstance(HttpScrapeEngine(allow_private_networks=True), ScrapeEngine)
    assert isinstance(BrowserScrapeEngine(allow_private_networks=True), ScrapeEngine)
