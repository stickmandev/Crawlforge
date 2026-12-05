"""Unit tests for scrape URL validation / SSRF guards."""

from crawlforge.scraping.models import OutcomeCategory
from crawlforge.scraping.url_safety import validate_scrape_url


def test_rejects_blank_url() -> None:
    result = validate_scrape_url("  ")
    assert result.ok is False
    assert result.outcome == OutcomeCategory.INVALID_URL


def test_rejects_unsupported_scheme() -> None:
    result = validate_scrape_url("ftp://example.com/file")
    assert result.ok is False
    assert result.outcome == OutcomeCategory.INVALID_URL


def test_rejects_loopback_by_default() -> None:
    result = validate_scrape_url("http://127.0.0.1:8000/health", resolve_dns=False)
    assert result.ok is False
    assert result.outcome == OutcomeCategory.BLOCKED_URL


def test_allows_loopback_when_enabled() -> None:
    result = validate_scrape_url(
        "http://127.0.0.1:8000/health",
        allow_private_networks=True,
        resolve_dns=False,
    )
    assert result.ok is True
    assert result.normalized_url == "http://127.0.0.1:8000/health"


def test_rejects_private_literal_ip() -> None:
    result = validate_scrape_url("http://10.0.0.5/internal", resolve_dns=False)
    assert result.ok is False
    assert result.outcome == OutcomeCategory.BLOCKED_URL


def test_accepts_public_https_url() -> None:
    result = validate_scrape_url(
        "https://example.com/path?q=1",
        resolve_dns=False,
    )
    assert result.ok is True
    assert result.normalized_url == "https://example.com/path?q=1"


def test_strips_userinfo_from_normalized_url() -> None:
    result = validate_scrape_url(
        "https://user:secret@example.com/x",
        resolve_dns=False,
    )
    assert result.ok is True
    assert result.normalized_url == "https://example.com/x"
    assert "secret" not in (result.normalized_url or "")
