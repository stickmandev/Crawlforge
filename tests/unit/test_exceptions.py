"""Unit tests for exception hierarchy."""

from crawlforge.core.exceptions import (
    ConfigurationError,
    CrawlForgeError,
    NotFoundError,
    PersistenceError,
    ValidationError,
)


def test_base_error_message_and_code() -> None:
    err = CrawlForgeError("something broke")
    assert err.message == "something broke"
    assert err.code == "CrawlForgeError"
    assert str(err) == "something broke"


def test_custom_code() -> None:
    err = ValidationError("bad input", code="INVALID_URL")
    assert err.code == "INVALID_URL"


def test_subclasses_are_crawlforge_errors() -> None:
    assert issubclass(ConfigurationError, CrawlForgeError)
    assert issubclass(ValidationError, CrawlForgeError)
    assert issubclass(PersistenceError, CrawlForgeError)
    assert issubclass(NotFoundError, CrawlForgeError)
