"""Unit tests for response classifiers."""

from crawlforge.detection.classifiers import classify_scrape_result
from crawlforge.detection.models import CONFIDENCE_RULES, DiagnosticCategory
from crawlforge.scraping.models import OutcomeCategory, ScrapeResult


def _result(**kwargs: object) -> ScrapeResult:
    base = {
        "engine": "http",
        "requested_url": "https://example.com/page",
        "final_url": "https://example.com/page",
        "status_code": 200,
        "outcome": OutcomeCategory.SUCCESS,
        "duration_ms": 10.0,
    }
    base.update(kwargs)
    return ScrapeResult(**base)  # type: ignore[arg-type]


def test_access_denied_403() -> None:
    findings = classify_scrape_result(
        _result(status_code=403, outcome=OutcomeCategory.HTTP_CLIENT_ERROR)
    )
    assert findings[0].category == DiagnosticCategory.ACCESS_DENIED
    assert findings[0].confidence == CONFIDENCE_RULES["exact_status_code"]
    assert "permission" in findings[0].suggested_next_step.lower()


def test_rate_limited_429() -> None:
    findings = classify_scrape_result(
        _result(status_code=429, outcome=OutcomeCategory.HTTP_CLIENT_ERROR)
    )
    assert findings[0].category == DiagnosticCategory.RATE_LIMITED


def test_challenge_markers_alone() -> None:
    findings = classify_scrape_result(
        _result(
            status_code=200,
            body_text="<html>please complete the captcha</html>",
            outcome=OutcomeCategory.SUCCESS,
        )
    )
    categories = {f.category for f in findings}
    assert DiagnosticCategory.CHALLENGE_SUSPECTED in categories
    challenge = next(f for f in findings if f.category == DiagnosticCategory.CHALLENGE_SUSPECTED)
    assert challenge.confidence == CONFIDENCE_RULES["body_keyword_only"]


def test_timeout_and_dns() -> None:
    timeout = classify_scrape_result(
        _result(status_code=None, outcome=OutcomeCategory.TIMEOUT, error_message="timed out")
    )
    assert timeout[0].category == DiagnosticCategory.TIMEOUT

    dns = classify_scrape_result(
        _result(
            status_code=None,
            outcome=OutcomeCategory.NETWORK_ERROR,
            error_message="getaddrinfo failed DNS",
        )
    )
    assert dns[0].category == DiagnosticCategory.DNS_FAILURE


def test_unexpected_redirect() -> None:
    findings = classify_scrape_result(
        _result(
            requested_url="https://example.com/a",
            final_url="https://other.test/b",
            outcome=OutcomeCategory.SUCCESS,
            status_code=200,
        )
    )
    assert any(f.category == DiagnosticCategory.UNEXPECTED_REDIRECT for f in findings)


def test_empty_response() -> None:
    findings = classify_scrape_result(
        _result(status_code=200, body_text="   ", outcome=OutcomeCategory.SUCCESS)
    )
    assert any(f.category == DiagnosticCategory.EMPTY_RESPONSE for f in findings)


def test_success_without_signals() -> None:
    findings = classify_scrape_result(_result(body_text="<html>ok</html>"))
    assert findings[0].category == DiagnosticCategory.SUCCESS
