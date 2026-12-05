"""Unit tests for application settings."""

import pytest
from pydantic import ValidationError

from crawlforge.core.config import Settings, clear_settings_cache, get_settings


def test_default_settings_load(settings: Settings) -> None:
    assert settings.app_name == "CrawlForge"
    assert settings.app_env == "test"
    assert settings.default_max_concurrency == 3
    assert settings.default_max_retries == 2
    assert settings.default_request_timeout_seconds == 20.0


def test_get_settings_is_cached() -> None:
    clear_settings_cache()
    a = get_settings()
    b = get_settings()
    assert a is b


def test_is_test_flag(settings: Settings) -> None:
    assert settings.is_test is True
    assert settings.is_development is False


def test_invalid_database_url_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(DATABASE_URL="mysql://example/db")


def test_port_bounds() -> None:
    with pytest.raises(ValidationError):
        Settings(APP_PORT=0)

    with pytest.raises(ValidationError):
        Settings(APP_PORT=70000)


def test_concurrency_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        Settings(DEFAULT_MAX_CONCURRENCY=0)


def test_timeout_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        Settings(DEFAULT_REQUEST_TIMEOUT_SECONDS=0)
